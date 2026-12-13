# Database setup

The shared schema in 001_schema.sql is installed on Neon database datahelmai_db. It creates the five application tables, indexes and a NOLOGIN permission role, datahelm_reader.

For hosted access, provision a dedicated non-administrator PostgreSQL LOGIN role using a securely generated password, grant datahelm_reader to it, and configure DATABASE_URL privately with TLS enabled (sslmode=require). Do not use the database owner for AI-generated SQL. The login has not yet been provisioned.

002_seed.sql and 003_local_reader.sh are local Docker initialization scripts only. Do not run them on Neon. No synthetic data was inserted into Neon.
