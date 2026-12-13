"""Regression tests for the trust boundary and deterministic ETL logic."""
import pytest
from app.sql_policy import validate_sql
from app.agents.etl_analyst import profile_csv

def test_read_query():
    assert validate_sql("SELECT COUNT(*) FROM rides").endswith("LIMIT 200")

@pytest.mark.parametrize("sql", [
    "DELETE FROM rides", "SELECT * FROM pg_catalog.pg_class",
    "SELECT pg_sleep(10)", "SELECT * FROM rides; DROP TABLE rides",
    "SELECT * INTO copied FROM rides", "SELECT * FROM rides FOR UPDATE"
])
def test_reject_unsafe_sql(sql):
    with pytest.raises(ValueError):
        validate_sql(sql)

def test_profile():
    assert profile_csv(b"a,b\n1,\n2,3\n") == {
        "route": "etl", "columns": ["a","b"], "row_count": 2,
        "missing_values": {"a":0,"b":1}
    }

def test_bad_csv():
    with pytest.raises(ValueError):
        profile_csv(b"a,a\n1,2")
