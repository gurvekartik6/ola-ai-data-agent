"""Translate analytics questions into validated, read-only SQL."""
from app.llm import generate
from app.sql_policy import validate_sql
from app.database import read_query

SCHEMA = """
users(id, name, created_at)
vehicles(id, category)
rides(id, user_id, vehicle_id, distance_km, status, started_at)
payments(id, ride_id, amount, status)
ratings(id, ride_id, score)
"""

def analyze(question: str) -> dict:
    sql = generate(
        "Return exactly one PostgreSQL SELECT without markdown. "
        "Never request personal names; use aggregate analytics. Schema: " + SCHEMA,
        question
    )
    safe_sql = validate_sql(sql)
    rows = read_query(safe_sql)
    return {"route": "sql", "sql": safe_sql, "rows": rows}
