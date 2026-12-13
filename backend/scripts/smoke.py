"""Run non-mutating end-to-end checks against a configured backend."""
import argparse
import os
import sys
import httpx

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--with-gemini", action="store_true")
    args = parser.parse_args()
    token = os.environ.get("APP_TOKEN")
    if not token:
        from config.settings import get_settings
        secret = get_settings().app_token
        token = secret.get_secret_value() if secret else None
    if not token:
        parser.error("Configure APP_TOKEN privately.")
    checks = [("GET", "/api/live", 200, False),
              ("GET", "/api/ready", 200, False),
              ("GET", "/api/session", 401, False),
              ("GET", "/api/session", 200, True),
              ("GET", "/api/dashboard", 200, True)]
    if args.with_gemini:
        checks.append(("POST", "/api/ai/check", 200, True))
    failed = False
    with httpx.Client(base_url=args.url, timeout=65) as client:
        for method, route, expected, authenticated in checks:
            try:
                response = client.request(method, route, headers={"Authorization": "Bearer " + token} if authenticated else {})
                passed = response.status_code == expected
                print(f"{method} {route}: {'PASS' if passed else 'FAIL'} ({response.status_code})")
            except httpx.HTTPError:
                passed = False
                print(f"{method} {route}: FAIL (network error)")
            failed |= not passed
    return int(failed)

if __name__ == "__main__":
    sys.exit(main())
