from langgraph.graph import StateGraph, START, END
from state import AgentState
from nodes import planner_node, execution_node, response_node

def route_after_planner(state: AgentState):
    if state["planning_error"]:
        return "response"

    if state["plan"].get("unsupported"):
        return "response"

    return "execution"

def build_graph():
    graph = StateGraph(AgentState)

    graph.add_node("planner", planner_node)
    graph.add_node("execution", execution_node)
    graph.add_node("response", response_node)

    graph.add_edge(START, "planner")
    graph.add_conditional_edges(
        "planner",
        route_after_planner,
        {
            "execution": "execution",
            "response": "response"
        }
    )
    graph.add_edge("execution", "response")
    graph.add_edge("response", END)

    return graph.compile()