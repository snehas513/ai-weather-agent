import logging

from llm import (
  generate_execution_plan, 
  correct_execution_plan, 
  AVAILABLE_TOOLS, 
  review_execution_plan
)

from config import MAX_PLAN_CORRECTIONS

logger = logging.getLogger(__name__)


def validate_plan_structure(plan):
    if not isinstance(plan, dict):
        raise ValueError("Plan must be a dictionary")

    expected_keys = {
        "operations",
        "steps",
        "unsupported",
        "unsupported_operations"
    }

    if set(plan.keys()) != expected_keys:
        raise ValueError("Invalid plan keys")

    # Validate operations
    if not isinstance(plan["operations"], list):
        raise ValueError("Operations must be a list")

    for operation in plan["operations"]:
        if not isinstance(operation, dict):
            raise ValueError("Each operation must be a dictionary")

        if set(operation.keys()) != {"description", "supported"}:
            raise ValueError("Invalid operation keys")

        if not isinstance(operation["description"], str) or not operation["description"].strip():
            raise ValueError("Operation description must be a non-empty string")

        if not isinstance(operation["supported"], bool):
            raise ValueError("Operation supported must be a boolean")

    # Validate steps
    if not isinstance(plan["steps"], list):
        raise ValueError("Plan steps must be a list")

    for step in plan["steps"]:
        if not isinstance(step, dict):
            raise ValueError("Each step must be a dictionary")

        if set(step.keys()) != {"id", "tool", "arguments"}:
            raise ValueError("Invalid step keys")

        if not isinstance(step["id"], str) or not step["id"].strip():
            raise ValueError("Step ID must be a non-empty string")

        if not isinstance(step["tool"], str) or not step["tool"].strip():
            raise ValueError("Step tool must be a non-empty string")

        if not isinstance(step["arguments"], dict):
            raise ValueError("Step arguments must be a dictionary")

    step_ids = [step.get("id") for step in plan["steps"] if isinstance(step, dict)]

    if len(step_ids) != len(set(step_ids)):
        raise ValueError("Duplicate step ID")

    # Validate step dependencies
    step_positions = {
        step["id"]: index
        for index, step in enumerate(plan["steps"])
    }

    for index, step in enumerate(plan["steps"]):
        for value in step["arguments"].values():
            if isinstance(value, dict) and "from_step" in value:
                dependency_id = value["from_step"]

                if not isinstance(dependency_id, str) or not dependency_id.strip():
                    raise ValueError("Invalid step dependency ID")

                if dependency_id not in step_positions:
                    raise ValueError(
                        f"Referenced step does not exist: {dependency_id}"
                    )

                if step_positions[dependency_id] >= index:
                    raise ValueError(
                        f"Step dependency must reference an earlier step: {dependency_id}"
                    )
                
    # Validate unsupported flag
    if not isinstance(plan["unsupported"], bool):
        raise ValueError("Unsupported must be a boolean")

    # Validate unsupported operations
    if not isinstance(plan["unsupported_operations"], list):
        raise ValueError("Unsupported operations must be a list")

    if not all(
        isinstance(operation, str)
        for operation in plan["unsupported_operations"]
    ):
        raise ValueError("Unsupported operations must contain only strings")

    # Check consistency between operations and unsupported_operations
    expected_unsupported = [
        operation["description"]
        for operation in plan["operations"]
        if not operation["supported"]
    ]

    if plan["unsupported_operations"] != expected_unsupported:
        raise ValueError("Unsupported operations do not match operations list")

    # Check consistency of unsupported flag
    all_unsupported = (
        bool(plan["operations"])
        and all(not operation["supported"] for operation in plan["operations"])
    )

    if plan["unsupported"] != all_unsupported:
        raise ValueError("Unsupported flag does not match operations list")

    # Check execution steps
    has_supported_operations = any(
        operation["supported"]
        for operation in plan["operations"]
    )

    if has_supported_operations and not plan["steps"]:
        raise ValueError("Supported operations must have execution steps")

    if not has_supported_operations and plan["steps"]:
        raise ValueError("Fully unsupported plan cannot contain execution steps")

    return True

def validate_plan_tools(user_input, plan):
    available_tool_names = {
        tool["function"]["name"]
        for tool in AVAILABLE_TOOLS
    }

    if not plan["steps"]:
        if plan["unsupported"]:
            return plan["unsupported_operations"]

        raise ValueError("Plan has no execution steps")

    if plan["unsupported"]:
        raise ValueError("Plan with execution steps cannot be fully unsupported")

    for step in plan["steps"]:
        if step["tool"] not in available_tool_names:
            raise ValueError(
                f"Tool '{step['tool']}' is not available"
            )

        if step["tool"] == "get_weather_by_city":
            city = step["arguments"]["city"]

            if city.lower() not in user_input.lower():
                raise ValueError(
                    f"Weather requested for '{city}', "
                    "but that city was not mentioned in the user request"
                )

    return plan["unsupported_operations"]

def validate_semantic_review(review):

    if not isinstance(review, dict):
        raise ValueError("Semantic review must be a JSON object")

    if set(review.keys()) != {"valid", "reason"}:
        raise ValueError(
            "Semantic review must contain exactly 'valid' and 'reason'"
        )

    if not isinstance(review["valid"], bool):
        raise ValueError("'valid' must be a boolean")

    if not isinstance(review["reason"], str) or not review["reason"].strip():
        raise ValueError("'reason' must be a non-empty string")

def generate_validated_plan(user_input, conversation_history, tool_result_history):

    plan = None
    invalid_plan = None

    for attempt in range(MAX_PLAN_CORRECTIONS + 1):

        try:
            if attempt == 0:
                plan = generate_execution_plan(
                    user_input,
                    conversation_history,
                    tool_result_history
                )
            else:
                plan = correct_execution_plan(
                    user_input,
                    invalid_plan,
                    validation_error
                )

            logger.debug("Generated plan: %s", plan)

            validate_plan_structure(plan)

            unsupported_operations = validate_plan_tools(user_input, plan)

            review = review_execution_plan(
                user_input, 
                plan,
                conversation_history,
                tool_result_history
            )

            validate_semantic_review(review)

            if not review["valid"]:
                raise ValueError(review["reason"])

            return {
                "plan": plan,
                "unsupported_operations": unsupported_operations
            }

        except ValueError as error:
            logger.warning("Plan validation failed: %s", error)

            invalid_plan = plan if plan is not None else str(error)
            validation_error = error

            if attempt == MAX_PLAN_CORRECTIONS:
                raise

    raise ValueError("Unable to generate a valid execution plan")