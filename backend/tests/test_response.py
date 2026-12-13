"""Structured result cards and conservative built-in planner."""
import pytest
from app.agents.local_plan import plan
from app.agents.response import structure
from app.agents.visualization import chart_for

def test_count_and_preview():
    assert "COUNT(*)" in plan("How many records are there?",[])["sql"]
    assert plan("Show the first 10 records",[])["sql"].endswith("LIMIT 10")
    assert plan("Summarize data quality and missing values",[])["route"]=="profile"

def test_local_mode_rejects_unsupported_filters():
    with pytest.raises(ValueError):
        plan("How many records have status failed?",[])
    assert 'SUM("revenue")' in plan("Total revenue",[{"name":"revenue","type":"REAL"}])["sql"]

def test_response_is_grounded():
    answer=structure({"route":"sql","rows":[{"total_revenue":1234}],"analyzed_rows":100})
    assert answer["findings"]==[{"label":"Total revenue","value":"1,234"}]
    assert "100" in answer["summary"]

def test_chart_avoids_duplicate_categories():
    assert chart_for([{"month":"2026-01","total":2},{"month":"2026-02","total":5}])["kind"]=="line"
    assert chart_for([{"x":"a","n":2},{"x":"a","n":3}]) is None
