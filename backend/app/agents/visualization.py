"""Choose a chart deterministically without spending an additional model request."""
from decimal import Decimal
import re

def chart_for(rows):
    if len(rows)<2 or len(rows)>50:
        return None
    columns=list(rows[0])
    numeric=[c for c in columns if all(r.get(c) is None or isinstance(r[c],(int,float,Decimal)) and not isinstance(r[c],bool) for r in rows) and any(r.get(c) is not None for r in rows)]
    for x in columns:
        if x in numeric or not all(isinstance(r.get(x),str) and len(r[x])<=100 for r in rows):
            continue
        if len({r[x] for r in rows})!=len(rows) or not numeric:
            continue
        date_axis=all(re.fullmatch(r"\d{4}-\d{2}(?:-\d{2})?",r[x]) for r in rows)
        return {"kind":"line" if date_axis else "bar","x":x,"y":numeric[0]}
    return None
