"""Deterministic, deliberately narrow local planner; reject ambiguous questions."""
import re

def plan(question,columns):
    q=question.strip()
    if re.match(r"(?i)^select\b",q):
        return {"route":"sql","sql":q}
    text=re.sub(r"\s+"," ",q.lower().strip(" ?."))
    if text in {"summarize data quality and missing values","describe the dataset columns","show missing values","profile dataset","summarize dataset","dataset overview","show schema","show data quality"}:
        return {"route":"profile","sql":""}
    if re.fullmatch(r"(?:how many (?:rows|records)(?: are there)?|(?:count|total number of) (?:all )?(?:rows|records)|count the records)",text):
        return {"route":"sql","sql":"SELECT COUNT(*) AS total_records FROM data"}
    preview=re.fullmatch(r"(?:show (?:the )?first|preview) (\d+) (?:rows|records)",text)
    if preview:
        n=min(max(int(preview.group(1)),1),200)
        return {"route":"sql","sql":f"SELECT * FROM data LIMIT {n}"}
    if text in {"preview","sample","show preview"}:
        return {"route":"sql","sql":"SELECT * FROM data LIMIT 10"}
    match=re.fullmatch(r"(?:show |calculate |what is )?(?:the )?(sum|total|average|mean|minimum|maximum|min|max)(?: of)? (.+)",text)
    if match:
        op,target=match.groups()
        target=target.strip().replace(" ","_")
        matches=[c["name"] for c in columns if target==c["name"].lower() and c["type"] in {"INTEGER","REAL"}]
        if len(matches)==1 and re.fullmatch(r"[a-z_][a-z0-9_]{0,62}",matches[0]):
            name=matches[0]
            fn={"sum":"SUM","total":"SUM","average":"AVG","mean":"AVG","min":"MIN","minimum":"MIN","max":"MAX","maximum":"MAX"}[op]
            return {"route":"sql","sql":f'SELECT {fn}("{name}") AS {fn.lower()}_value FROM data'}
    raise ValueError("Built-in mode supports dataset profiles, record counts, previews, single-column aggregates and explicit read-only SQL.")
