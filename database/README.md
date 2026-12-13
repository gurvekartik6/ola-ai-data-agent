# Database setup

The shared schema in 001_schema.sql is installed on Neon database datahelmai_db. It contains five tables and indexes. The NOLOGIN role datahelm_reader provides restricted permissions.

Hosted application login datahelm_app has been provisioned. Actual SQL under that role verified reads, no insert/update/delete/truncate, no schema creation, and no access to users.name. Obtain its connection URI through the Neon dashboard and configure DATABASE_URL privately with TLS (sslmode=require). Do not use the owner connection for generated SQL.

All five hosted tables were empty at verification. The original dataset was unavailable. See ../datasets/README.md for import instructions. Use a separately authorized write connection for import only.

002_seed.sql and 003_local_reader.sh are local Docker initialization scripts only. Do not run them on Neon.
