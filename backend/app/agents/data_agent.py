"""LangGraph supervisor for SQL analysis and ETL profiling guidance."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from app.llm import generate
from app.agents.sql_analyst import analyze

class AgentState(TypedDict, total=False):
    question: str
    route: str
    result: dict

def supervisor(state: AgentState):
    route = generate("Classify as SQL for ride data analytics, or ETL for CSV processing. Return SQL or ETL only.", state["question"])
    route = route.strip().upper()
    if route not in {"SQL", "ETL"}:
        raise ValueError("Unsupported agent route.")
    return {"route": route.lower()}

def sql_node(state: AgentState):
    return {"result": analyze(state["question"])}

def etl_node(state: AgentState):
    return {"result": {"route": "etl", "message": "Upload a CSV using the profiling endpoint to inspect missing values and columns."}}

builder = StateGraph(AgentState)
builder.add_node("supervisor", supervisor)
builder.add_node("sql", sql_node)
builder.add_node("etl", etl_node)
builder.add_edge(START, "supervisor")
builder.add_conditional_edges("supervisor", lambda state: state["route"], {"sql": "sql", "etl": "etl"})
builder.add_edge("sql", END)
builder.add_edge("etl", END)
graph = builder.compile()

def run_agent(question: str) -> dict:
    return graph.invoke({"question": question})["result"]
