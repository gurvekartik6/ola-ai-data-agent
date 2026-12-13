"""Run authenticated non-mutating live API checks (login creates a session)."""
import argparse
import getpass
import sys
import httpx

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--email", required=True)
    parser.add_argument("--with-gemini", action="store_true")
    args = parser.parse_args()
    password = getpass.getpass("Account password: ")
    failed = False
    with httpx.Client(base_url=args.url, timeout=90) as client:
        try:
            login = client.post("/api/auth/login", json={"email":args.email,"password":password})
            if login.status_code != 200:
                print(f"Login failed ({login.status_code})")
                return 1
            headers = {"Authorization":"Bearer " + login.json()["token"]}
            checks = [("GET","/api/live",200,False),("GET","/api/ready",200,False),
                      ("GET","/api/session",401,False),("GET","/api/session",200,True),
                      ("GET","/api/dashboard",200,True),("GET","/api/datasets",200,True),("GET","/api/conversations",200,True)]
            if args.with_gemini:
                checks.append(("POST","/api/ai/check",200,True))
            try:
                for method, route, expected, authenticated in checks:
                    response = client.request(method, route, headers=headers if authenticated else {})
                    passed = response.status_code == expected
                    print(f"{method} {route}: {'PASS' if passed else 'FAIL'} ({response.status_code})")
                    failed |= not passed
            finally:
                logout = client.post("/api/auth/logout",headers=headers)
                failed |= logout.status_code != 200
        except (httpx.HTTPError, ValueError, KeyError):
            print("Smoke test failed: network or invalid response.")
            return 1
    return int(failed)

if __name__ == "__main__":
    sys.exit(main())
