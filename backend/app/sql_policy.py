"""Allow only a bounded SELECT over explicitly approved source relations."""
import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

TABLES = {"users", "vehicles", "rides", "payments", "ratings"}
FUNCTIONS = {"COUNT","SUM","AVG","MIN","MAX","ROUND","COALESCE","DATE_TRUNC",
             "TIMESTAMP_TRUNC","CAST","EXTRACT","LOWER","UPPER","ABS"}

def validate_sql(sql: str, tables=None, dialect="postgres", schema=None) -> str:
    allowed = TABLES if tables is None else set(tables)
    if not isinstance(sql,str) or len(sql)>12000:
        raise ValueError("Invalid query length.")
    try:
        statements = sqlglot.parse(sql, read=dialect)
    except ParseError as exc:
        raise ValueError("Invalid SQL.") from exc
    if len(statements)!=1 or not isinstance(statements[0],exp.Select):
        raise ValueError("Only a single SELECT is allowed.")
    tree = statements[0]
    for select in tree.find_all(exp.Select):
        if any(select.args.get(k) for k in ("into","locks","with","with_")):
            raise ValueError("SELECT INTO, locking and CTEs are not allowed.")
    if not list(tree.find_all(exp.Table)):
        raise ValueError("Query must reference an approved table.")
    for table in tree.find_all(exp.Table):
        if not isinstance(table.this,exp.Identifier) or table.name not in allowed or table.db or table.catalog:
            raise ValueError("Table is outside the analytics allowlist.")
        if schema:
            table.set("db",exp.to_identifier(schema,quoted=True))
            table.set("this",exp.to_identifier(table.name,quoted=True))
    for col in tree.find_all(exp.Column):
        if col.db or col.catalog:
            raise ValueError("Use unqualified columns or table aliases.")
    for fn in tree.find_all(exp.Func):
        name=fn.name.upper() if isinstance(fn,exp.Anonymous) else fn.sql_name()
        if name not in FUNCTIONS:
            raise ValueError("Function is outside the analytics allowlist.")
    for node in tree.walk():
        if isinstance(node,(exp.DDL,exp.DML,exp.Command,exp.Dot)):
            raise ValueError("Mutating or qualified executable expressions are forbidden.")
    return "SELECT * FROM ("+tree.sql(dialect=dialect)+") AS result LIMIT 200"
