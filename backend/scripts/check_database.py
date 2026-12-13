"""Diagnose local-to-Neon connectivity without printing connection secrets."""
import argparse
import sys
import psycopg
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from config.settings import get_settings

def explain(exc):
    """Classify errors locally; do not print raw driver messages or DSNs."""
    state = getattr(exc, "sqlstate", None)
    msg = str(exc).lower()
    if state == "28P01" or "password authentication failed" in msg:
        return "Authentication failed: copy a fresh URI for the correct role from Neon."
    if "channel binding" in msg:
        return "Channel binding negotiation failed: update psycopg[binary] and use the URI from Neon."
    if "unsupported startup parameter" in msg:
        return "Pooler rejected a startup option: use the current backend or test the direct endpoint."
    if state == "42501" or "permission denied" in msg:
        return "Database permission denied: verify the configured role."
    if state == "42P01":
        return "Required table missing: check database, branch and migrations."
    if "could not translate host" in msg or "getaddrinfo" in msg or "name or service" in msg:
        return "DNS resolution failed: check network and Neon hostname."
    if "timeout" in msg or "timed out" in msg:
        return "Connection or statement timeout: check network, firewall and compute status."
    if "certificate" in msg or "ssl" in msg or "tls" in msg:
        return "TLS connection failed: update the driver and check TLS/network configuration."
    if "connection refused" in msg or "connection reset" in msg or "server closed" in msg:
        return "Connection interrupted: check network, firewall and compute status."
    return f"Driver error: {type(exc).__name__}; SQLSTATE={state or 'not provided'}."

def check(label, secret, expected_role, query, direct=False):
    if not secret:
        print(f"{label}: FAIL — environment variable missing.")
        return False
    try:
        params = conninfo_to_dict(secret.get_secret_value())
        host = params.get("host", "")
        print(f"{label}: configured role={params.get('user')}, database={params.get('dbname')}, host={host}")
        if direct and host.endswith(".neon.tech") and "-pooler." in host:
            params["host"] = host.replace("-pooler.", ".", 1)
        dsn = make_conninfo(**params)
        with psycopg.connect(dsn, connect_timeout=15, prepare_threshold=None) as conn:
            conn.execute("SET LOCAL statement_timeout = '10s'")
            conn.execute("SET LOCAL lock_timeout = '3s'")
            role, db = conn.execute("SELECT current_user, current_database()").fetchone()
            conn.execute(query)
            if role != expected_role or db != "datahelmai_db":
                print(f"{label}: FAIL — unexpected role or database ({role}, {db}).")
                return False
            print(f"{label}: PASS — {role} connected to {db}.")
        return True
    except psycopg.Error as exc:
        print(f"{label}: FAIL — {explain(exc)}")
        return False
    except ValueError:
        print(f"{label}: FAIL — invalid connection string format.")
        return False

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--direct", action="store_true", help="Test Neon direct host instead of pooled host; does not change configuration.")
    args = parser.parse_args()
    print("psycopg:", psycopg.__version__, "| libpq:", psycopg.pq.version())
    try:
        s = get_settings()
    except Exception as exc:
        print(f"Configuration failed: {type(exc).__name__}. Check backend/.env; values are not printed.")
        return 1
    analytics = check("DATABASE_URL", s.database_url, "datahelm_app",
                      "SELECT 1 FROM analytics.rides LIMIT 1", args.direct)
    workspace = check("WORKSPACE_DATABASE_URL", s.workspace_database_url, "datahelm_workspace",
                      "SELECT 1 FROM workspace.accounts LIMIT 1", args.direct)
    return 0 if analytics and workspace else 1

if __name__ == "__main__":
    sys.exit(main())
