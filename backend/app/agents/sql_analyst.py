"""Translate analytics questions into validated, read-only SQL."""
from app.llm import generate
from app.sql_policy import validate_sql
from app.database import read_query

SCHEMA = """
users(user_id, city, province, user_type, signup_date, is_active)
vehicles(vehicle_id, driver_id, make, model, year, color, is_active)
rides(ride_id, rider_id, driver_id, requested_date, requested_hour, duration_minutes, distance_km, fare, surge_multiplier, status, cancellation_reason)
payments(payment_id, ride_id, user_id, amount, payment_method, payment_status, payment_date)
ratings(rating_id, ride_id, rider_id, driver_id, rating, rated_date)
Join users.user_id to rider_id/driver_id/user_id and rides.ride_id to payments/ratings. Ride statuses: completed, cancelled, in_progress, requested. Payment statuses: completed, failed, refunded. No currency unit is assumed.
"""

def analyze(question: str) -> dict:
    sql = generate(
        "Return exactly one PostgreSQL SELECT without markdown. "
        "Use only unqualified table names and aggregate analytics. Schema: " + SCHEMA,
        question
    )
    safe_sql = validate_sql(sql)
    return {"route": "sql", "sql": safe_sql, "rows": read_query(safe_sql)}
