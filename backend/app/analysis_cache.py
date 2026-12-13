"""Private, bounded per-process cache of immutable CSV analysis databases."""
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import RLock, BoundedSemaphore
from time import monotonic
from uuid import uuid4

MAX_ENTRIES = 8
MAX_BYTES = 256 * 1024 * 1024
MAX_FILE_BYTES = 64 * 1024 * 1024
IDLE_SECONDS = 1800

@dataclass
class Entry:
    path: Path
    size: int
    touched: float
    busy: bool = False

class AnalysisCache:
    def __init__(self):
        self._root = TemporaryDirectory(prefix="datahelm-cache-")
        self._entries = {}
        self._lock = RLock()
        # Fixed stripes avoid unbounded per-dataset lock allocation.
        self._stripes = [RLock() for _ in range(32)]
        self._slots = BoundedSemaphore(4)

    def _stripe(self, key):
        return self._stripes[hash(key) % len(self._stripes)]

    def _remove(self, key):
        entry = self._entries[key]
        entry.path.unlink(missing_ok=True)
        del self._entries[key]

    def _prune(self, now, reserve=0, adding=False):
        for key, entry in list(self._entries.items()):
            if not entry.busy and now - entry.touched >= IDLE_SECONDS:
                self._remove(key)
        while (len(self._entries) + int(adding) > MAX_ENTRIES or
               sum(e.size for e in self._entries.values()) + reserve > MAX_BYTES):
            idle = [(e.touched, key) for key, e in self._entries.items() if not e.busy]
            if not idle:
                raise ValueError("Analysis cache is temporarily full. Retry shortly.")
            self._remove(min(idle)[1])

    @contextmanager
    def lease(self, key, build, authorize=None):
        """Build once per account/dataset; pin file until the query closes."""
        with self._slots, self._stripe(key):
            if authorize is not None:
                authorize()
            with self._lock:
                self._prune(monotonic())
                entry = self._entries.get(key)
                if entry is not None:
                    entry.busy = True
            if entry is None:
                path = Path(self._root.name) / (uuid4().hex + ".sqlite")
                try:
                    build(path)
                    size = path.stat().st_size
                    if size > MAX_FILE_BYTES:
                        raise ValueError("Materialized dataset exceeds cache capacity.")
                    entry = Entry(path, size, monotonic(), True)
                    with self._lock:
                        self._prune(monotonic(), size, adding=True)
                        self._entries[key] = entry
                except BaseException:
                    path.unlink(missing_ok=True)
                    raise
            try:
                yield entry.path
            finally:
                with self._lock:
                    entry.busy = False
                    entry.touched = monotonic()

    def invalidate(self, key):
        """Delete a cached copy only after its active query has closed."""
        with self._stripe(key), self._lock:
            if key in self._entries:
                self._remove(key)

cache = AnalysisCache()
