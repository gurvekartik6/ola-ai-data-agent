"""Refresh due live-source catalogs for an explicitly selected account.

Schedule this command using your deployment's cron facility. Live query results
are read directly from PostgreSQL; this job refreshes schema metadata, not rows.
"""
import argparse
from datetime import datetime,timedelta,timezone
from uuid import UUID
from app.sources.store import list_sources
from app.sources.router import refresh_source
from fastapi import HTTPException

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--account-id",required=True,type=UUID)
    args=parser.parse_args()
    failures=0
    for row in list_sources(args.account_id):
        if row["kind"]!="postgres":
            continue
        due=row["refreshed_at"] is None or row["refreshed_at"]+timedelta(minutes=row["refresh_minutes"])<=datetime.now(timezone.utc)
        if not due:
            continue
        try:
            refresh_source(args.account_id,row["id"])
            print(f'{row["id"]}: refreshed')
        except HTTPException:
            failures+=1
            print(f'{row["id"]}: failed')
    return int(failures>0)

if __name__=="__main__":
    raise SystemExit(main())
