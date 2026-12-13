"""Produce evidence-based response sections without sending result rows to a model."""
import re

def label(value):
    return str(value).replace("_"," ").strip().capitalize()

def display(value):
    if value is None:
        return "Not available"
    if isinstance(value,float):
        return format(value,",.6g")
    if isinstance(value,int):
        return f"{value:,}"
    return str(value)[:300]

def structure(result):
    if result.get("route")=="profile":
        p=result["profile"]
        missing=sum(c["missing"] for c in p["columns"])
        return {"title":"Dataset quality report","summary":f'Inspected {p["row_count"]:,} records across {p["chunk_count"]:,} chunks.',
                "findings":[{"label":"Columns","value":str(len(p["columns"]))},{"label":"Missing cells","value":f"{missing:,}"}],
                "note":"Blank and whitespace-only cells count as missing."}
    rows=result.get("rows",[])
    findings=[]
    if len(rows)==1:
        findings=[{"label":label(k),"value":display(v)} for k,v in list(rows[0].items())[:8]]
    return {"title":"Analysis result","summary":f'The query evaluated {result.get("analyzed_rows",0):,} input records and returned {len(rows):,} displayed result rows.' if rows else "No records matched this query.",
            "findings":findings,
            "note":"The displayed result is capped; use an aggregate query for complete totals." if result.get("truncated") else "Results are computed from the selected CSV, not estimated by the model."}
