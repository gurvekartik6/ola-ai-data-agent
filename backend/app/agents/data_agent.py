"""LangGraph routes CSV questions to deterministic profiling or SQL analytics."""
import json
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.llm import generate
from app.agents.sql_analyst import analyze

class AgentState(TypedDict,total=False):
    question: str
    account_id: str
    dataset: dict
    history: list
    route: str
    result: dict

def supervisor(state:AgentState):
    prompt=json.dumps({"question":state["question"],"prior_turns":state.get("history",[])},ensure_ascii=False)
    route=generate("Classify CSV questions. Return PROFILE only for missing values, schema or dataset-quality summaries. "
                   "Return SQL for analytical calculations, filters, trends and comparisons. Return one word.",prompt).strip().upper()
    return {"route":"profile" if route=="PROFILE" else "sql"}

def sql_node(state:AgentState):
    return {"result":analyze(state["question"],state["account_id"],state["dataset"],state.get("history"))}

def profile_node(state:AgentState):
    metadata=state["dataset"]["metadata"]
    return {"result":{"route":"profile","profile":metadata,
                      "message":"Profile calculated from every accepted CSV record."}}

builder=StateGraph(AgentState)
builder.add_node("supervisor",supervisor)
builder.add_node("sql",sql_node)
builder.add_node("profile",profile_node)
builder.add_edge(START,"supervisor")
builder.add_conditional_edges("supervisor",lambda s:s["route"],{"sql":"sql","profile":"profile"})
builder.add_edge("sql",END)
builder.add_edge("profile",END)
graph=builder.compile()

def run_agent(question,account_id,dataset,history=None):
    return graph.invoke({"question":question,"account_id":str(account_id),"dataset":dataset,"history":history or []})["result"]
