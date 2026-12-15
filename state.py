from typing import TypedDict


class AgentState(TypedDict):
    conversation_history: list
    tool_result_history: list
    plan: dict
    execution_results: dict
    planning_error: bool
    execution_error: bool
    unsupported_operations: list