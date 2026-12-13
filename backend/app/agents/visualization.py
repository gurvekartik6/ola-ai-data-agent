"""Suggest a chart using only result-column names and numeric type information."""
import json
from decimal import Decimal
from app.llm import generate

def chart_for(rows):
    if not rows or len(rows)<2:
        return None
    columns=list(rows[0])
    numeric=[c for c in columns if all(r.get(c) is None or isinstance(r[c],(int,float,Decimal)) and not isinstance(r[c],bool) for r in rows)
             and any(r.get(c) is not None for r in rows)]
    dimensions=[c for c in columns if c not in numeric]
    if not numeric or not dimensions:
        return None
    # The model chooses a chart specification, not executable plotting code.
    try:
        spec=json.loads(generate("Return JSON only with kind (bar or line), x and y. Choose from the supplied columns.",
            json.dumps({"dimensions":dimensions,"numeric":numeric})))
        if spec.get("kind") in {"bar","line"} and spec.get("x") in dimensions and spec.get("y") in numeric:
            return {k:spec[k] for k in ("kind","x","y")}
    except Exception:
        pass
    return {"kind":"bar","x":dimensions[0],"y":numeric[0]}
