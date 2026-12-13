#!/bin/sh
# This bootstrap runs only inside the local PostgreSQL container.
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=reader_password="$DATAHELM_READER_PASSWORD" <<'SQL'
ALTER ROLE datahelm_reader LOGIN PASSWORD :'reader_password';
SQL
