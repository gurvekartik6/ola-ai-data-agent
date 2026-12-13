"""No-provider fallback for common CSV questions and explicit read-only SQL."""
import re

def plan(question,columns):
    q=question.strip()
    lower=q.lower()
    if lower.startswith("select "):
        return {"route":"sql","sql":q}
    if any(w in lower for w in ("missing","quality","profile","column","schema","null","overview")):
        return {"route":"profile","sql":""}
    if any(w in lower for w in ("count","how many","number of","records","rows")) and " by " not in lower:
        return {"route":"sql","sql":"SELECT COUNT(*) AS total_records FROM data"}
    if lower.startswith(("show first","preview","sample")):
        return {"route":"sql","sql":"SELECT * FROM data LIMIT 10"}
    names={c["name"]:c for c in columns}
    normalized=re.sub(r"[^a-z0-9_]+"," ",lower)
    def mentioned(name):
        return re.search(r"\b"+re.escape(name.replace("_"," "))+r"\b",normalized) or re.search(r"\b"+re.escape(name)+r"\b",normalized)
    selected=[name for name,c in names.items() if mentioned(name) and c["type"] in {"INTEGER","REAL"}]
    agg=next((func for words,func in [(("average","mean"),"AVG"),(("sum","total"),"SUM"),(("maximum","highest"),"MAX"),(("minimum","lowest"),"MIN")] if any(w in lower for w in words)),None)
    if agg and len(selected)==1 and " by " not in lower:
        name=selected[0]
        return {"route":"sql","sql":f'SELECT {agg}("{name}") AS {agg.lower()}_{name} FROM data'}
    raise ValueError("Built-in analysis supports profiling, counts, previews and simple single-column aggregates. Use explicit read-only SQL or configure a local model for broader questions.")
