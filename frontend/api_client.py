"""Server-side API client. The browser never receives database credentials."""
import os
import httpx

class ApiError(Exception):
    pass

def request(path, *, method="GET", token=None, **kwargs):
    base = os.getenv("DATAHELM_API_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        with httpx.Client(timeout=httpx.Timeout(65, connect=5)) as client:
            response = client.request(method, base + path, headers=headers, **kwargs)
        if response.is_error:
            detail = response.json().get("detail")
            raise ApiError(detail if isinstance(detail, str) else "Request failed.")
        return response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ApiError("Backend is unavailable or returned an invalid response.") from exc
