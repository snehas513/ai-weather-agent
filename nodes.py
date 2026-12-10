from state import AgentState
from llm import generate_final_response
from planning import generate_validated_plan
from execution import execute_plan


def planner_node(state: AgentState):
    conversation_history = state["conversation_history"]
    tool_result_history = state["tool_result_history"]
    user_input = conversation_history[-1]["content"]

    print(f'planner_node: {state} \n')

    try:
        plan = generate_validated_plan(
            user_input,
            conversation_history[:-1],
            tool_result_history
        )

    except ValueError:
        return {
            "plan": {
                "steps": [],
                "unsupported": True
            },
            "execution_results": {},
            "planning_error": True
        }

    return {
        "plan": plan,
        "planning_error": False
    }

def execution_node(state: AgentState):
    plan = state["plan"]

    print(f'execution_node: {state} \n')

    if state["planning_error"] or plan.get("unsupported"):
        return {}

    results = execute_plan(plan["steps"])

    tool_result_history = state["tool_result_history"].copy()

    user_input = state["conversation_history"][-1]["content"]

    for step in plan["steps"]:
        tool_result_history.append({
            "user_request": user_input,
            "tool": step["tool"],
            "arguments": step["arguments"],
            "result": results[step["id"]]
        })

    return {
        "tool_result_history": tool_result_history,
        "execution_results": results
    }

def response_node(state: AgentState):
    conversation_history = state["conversation_history"].copy()

    plan = state["plan"]

    if state["planning_error"]:
        answer = "I couldn't generate a valid execution plan. Please try rephrasing your request."

    elif plan.get("unsupported"):
        answer = "Sorry, I cannot handle that request yet."

    else:
        answer = generate_final_response(
            conversation_history[-1]["content"],
            plan,
            state["execution_results"]
        )

    conversation_history.append({
        "role": "assistant",
        "content": answer
    })

    return {
        "conversation_history": conversation_history
    }