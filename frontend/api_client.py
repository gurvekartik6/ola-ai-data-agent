"""Server-side API client with explicit session and transport errors."""
import os
import httpx

class ApiError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status

def request(path, *, method="GET", token=None, **kwargs):
    base = os.getenv("DATAHELM_API_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        with httpx.Client(timeout=httpx.Timeout(180, connect=8)) as client:
            response = client.request(method, base + path, headers=headers, **kwargs)
        if response.is_error:
            try:
                detail = response.json().get("detail")
            except ValueError:
                detail = None
            raise ApiError(detail if isinstance(detail, str) else "Request failed. Check the supplied values.", response.status_code)
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ApiError("Backend connection interrupted or unavailable. Check the API server and retry.") from exc
