import logging

from execution import execute_plan
from llm import generate_final_response
from planning import generate_validated_plan
from state import AgentState

logger = logging.getLogger(__name__)

def planner_node(state: AgentState):
    conversation_history = state["conversation_history"]
    tool_result_history = state["tool_result_history"]
    user_input = conversation_history[-1]["content"]

    logger.debug("Planner node state: %s", state)

    try:
        planning_result = generate_validated_plan(
            user_input,
            conversation_history[:-1],
            tool_result_history
        )

        plan = planning_result["plan"]
        unsupported_operations = planning_result["unsupported_operations"]

    except ValueError as e:
        logger.warning("Planner failed: %s", e)

        return {
            "plan": {
                "steps": [],
                "unsupported": True
            },
            "unsupported_operations": [],
            "execution_results": {},
            "planning_error": True
        }

    return {
        "plan": plan,
        "unsupported_operations": unsupported_operations,
        "planning_error": False
    }

def execution_node(state: AgentState):
    plan = state["plan"]

    logger.debug("Execution node state: %s", state)

    if state["planning_error"] or plan.get("unsupported"):
        return {}

    try:
        execution = execute_plan(plan["steps"])

        if not execution["success"]:
            return {
                "execution_results": execution,
                "execution_error": True
            }

        results = execution["results"]

    except ValueError as e:
        logger.warning("Execution failed: %s", e)

        return {
            "execution_results": {
                "success": False,
                "error": str(e)
            },
            "execution_error": True
        }

    tool_result_history = state["tool_result_history"].copy()

    user_input = state["conversation_history"][-1]["content"]

    for step in plan["steps"]:
        step_result = results[step["id"]]

        tool_result_history.append({
            "user_request": user_input,
            "tool": step["tool"],
            "arguments": step_result["arguments"],
            "result": step_result["result"]
        })

    return {
        "tool_result_history": tool_result_history,
        "execution_results": execution,
        "execution_error": False
    }
    
def response_node(state: AgentState):
    conversation_history = state["conversation_history"].copy()

    plan = state["plan"]

    logger.debug("Response node state: %s", state)

    if state["planning_error"]:
        answer = "I couldn't generate a valid execution plan. Please try rephrasing your request."

    elif plan.get("unsupported"):
        answer = "Sorry, I cannot handle that request yet."

    # elif state["execution_error"]:
    #     answer = "Sorry, I couldn't complete your request. Please try again."

    else:
        answer = generate_final_response(
            conversation_history[-1]["content"],
            plan,
            state["execution_results"],
            state["unsupported_operations"]
        )

    conversation_history.append({
        "role": "assistant",
        "content": answer
    })

    return {
        "conversation_history": conversation_history
    }