"""Connect only to administrator-approved external PostgreSQL hosts."""
import ipaddress
import re
import socket
import psycopg
from psycopg.rows import dict_row
from psycopg import sql
from cryptography.fernet import Fernet
from config.settings import get_settings
from app.sql_policy import validate_sql

NAME = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")
TYPES = {"smallint","integer","bigint","numeric","real","double precision","text","character varying","character","boolean","date","timestamp without time zone","timestamp with time zone","uuid"}

def cipher():
    key = get_settings().source_encryption_key
    if not key:
        raise ValueError("External connectors require SOURCE_ENCRYPTION_KEY.")
    return Fernet(key.get_secret_value().encode())

def encrypt(password):
    return cipher().encrypt(password.encode()).decode()

def connect_source(config, encrypted):
    host = config["host"].lower()
    allowed = {h.strip().lower() for h in get_settings().source_allowed_hosts.split(",") if h.strip()}
    if host not in allowed or not NAME.fullmatch(config["schema"]):
        raise ValueError("Host or schema not authorized by the deployment administrator.")
    if config["user"] in {"postgres","neondb_owner","root"}:
        raise ValueError("Use a dedicated read-only database login.")
    addresses = sorted({info[4][0] for info in socket.getaddrinfo(host,5432,type=socket.SOCK_STREAM)})
    if not addresses or any(not ipaddress.ip_address(a).is_global for a in addresses):
        raise ValueError("Source must resolve only to public addresses.")
    # Pin the resolved address; TLS still validates the original hostname.
    return psycopg.connect(host=host,hostaddr=addresses[0],port=5432,
        dbname=config["database"],user=config["user"],password=cipher().decrypt(encrypted.encode()).decode(),
        sslmode="verify-full",sslrootcert="system",connect_timeout=10,
        prepare_threshold=None,row_factory=dict_row)

def setup_read(conn):
    conn.execute("SET TRANSACTION READ ONLY")
    conn.execute("SET LOCAL statement_timeout = '5s'")
    conn.execute("SET LOCAL lock_timeout = '2s'")
    conn.execute("SET LOCAL search_path TO pg_catalog")

def discover(config, encrypted):
    with connect_source(config,encrypted) as conn:
        setup_read(conn)
        flags = conn.execute("SELECT rolsuper,rolcreaterole,rolcreatedb,rolbypassrls FROM pg_roles WHERE rolname=current_user").fetchone()
        if any(flags.values()):
            raise ValueError("Source role has administrative privileges.")
        if conn.execute("SELECT has_schema_privilege(current_user,%s,'CREATE') AS allowed",(config["schema"],)).fetchone()["allowed"]:
            raise ValueError("Source role must not create objects in the selected schema.")
        catalog = {}
        for table in config["tables"]:
            if not NAME.fullmatch(table):
                raise ValueError("Unsupported table identifier.")
            info = conn.execute("""SELECT column_name,data_type FROM information_schema.columns c
                JOIN information_schema.tables t USING(table_catalog,table_schema,table_name)
                WHERE c.table_schema=%s AND c.table_name=%s AND t.table_type='BASE TABLE'
                ORDER BY ordinal_position LIMIT 81""",(config["schema"],table)).fetchall()
            if not info or len(info)>80 or any(r["data_type"] not in TYPES or not NAME.fullmatch(r["column_name"]) for r in info):
                raise ValueError("Source table missing or unsupported column type/identifier.")
            permissions = conn.execute("""SELECT has_table_privilege(current_user,%s,'SELECT') AS readable,
                    has_table_privilege(current_user,%s,'INSERT,UPDATE,DELETE,TRUNCATE,TRIGGER,REFERENCES') AS writable""",
                    tuple(f'{config["schema"]}.{table}' for _ in range(2))).fetchone()
            if not permissions["readable"] or permissions["writable"]:
                raise ValueError("Selected tables require read-only privileges.")
            catalog[table] = {r["column_name"]:r["data_type"] for r in info}
        return catalog

def query_postgres(config, encrypted, catalog, statement):
    # Recheck privileges/schema before execution; qualify only approved relations.
    current = discover(config,encrypted)
    if current != catalog:
        raise ValueError("Schema changed. Refresh the source catalog first.")
    safe = validate_sql(statement,tables=set(catalog),schema=config["schema"])
    with connect_source(config,encrypted) as conn:
        setup_read(conn)
        rows = conn.execute(safe).fetchmany(200)
        return safe, rows
