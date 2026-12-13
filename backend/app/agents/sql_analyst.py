"""Execute an already-planned analytical SELECT over the selected dataset."""
from app.csv_store import query_dataset
from app.agents.visualization import chart_for

def analyze(statement,account_id,dataset):
    result=query_dataset(account_id,dataset["id"],statement)
    result["route"]="sql"
    result["chart"]=chart_for(result["rows"])
    return result
