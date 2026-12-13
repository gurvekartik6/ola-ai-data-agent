"""Restrict generated SQL to a small, explicit analytics surface."""
import sqlglot
from sqlglot import exp

TABLES = {"users", "vehicles", "rides", "payments", "ratings"}
FUNCTIONS = {"COUNT", "SUM", "AVG", "MIN", "MAX", "ROUND", "COALESCE",
             "DATE_TRUNC", "CAST", "EXTRACT", "LOWER", "UPPER", "ABS"}

def validate_sql(sql: str) -> str:
    statements = sqlglot.parse(sql, read="postgres")
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Only a single SELECT is allowed.")
    tree = statements[0]
    if tree.args.get("into") or tree.args.get("locks") or tree.args.get("with_"):
        raise ValueError("SELECT INTO, locking and CTEs are not allowed.")
    for table in tree.find_all(exp.Table):
        if table.name.lower() not in TABLES or table.db or table.catalog:
            raise ValueError("Table is outside the analytics allowlist.")
    for fn in tree.find_all(exp.Func):
        name = fn.name.upper() if isinstance(fn, exp.Anonymous) else fn.sql_name()
        if name not in FUNCTIONS:
            raise ValueError("Function is outside the analytics allowlist.")
    for node in tree.walk():
        if isinstance(node, (exp.DDL, exp.DML, exp.Command)):
            raise ValueError("Mutating SQL is forbidden.")
    # Wrap the query to cap output independently of the generated limit.
    return "SELECT * FROM (" + tree.sql(dialect="postgres") + ") AS result LIMIT 200"
