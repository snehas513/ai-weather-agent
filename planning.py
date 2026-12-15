import logging

from llm import generate_execution_plan, correct_execution_plan, classify_intent

logger = logging.getLogger(__name__)

def validate_plan_structure(plan):
    if not isinstance(plan, dict):
        raise ValueError("Plan must be a dictionary")

    if set(plan.keys()) != {"steps", "unsupported"}:
        raise ValueError("Invalid plan keys")

    if not isinstance(plan["steps"], list):
        raise ValueError("Plan steps must be a list")

    if not isinstance(plan["unsupported"], bool):
        raise ValueError("Unsupported must be a boolean")

    if plan["unsupported"] and plan["steps"]:
        raise ValueError("Unsupported plan cannot contain execution steps")

    if not plan["unsupported"] and not plan["steps"]:
        raise ValueError("Supported plan must contain execution steps")

    return True

def validate_plan_intent(user_input, intents, plan):

    allowed_tools = {
        "weather": {"get_weather_by_city"},
        "calculation": {"calculator"},
        "temperature_conversion": {"convert_temperature"}
    }

    if intents == ["unsupported"]:
        if plan["unsupported"] and not plan["steps"]:
            return ["unsupported"]

        raise ValueError("Unsupported intent cannot have execution steps")
    
    supported_intents = [
        intent for intent in intents
        if intent in allowed_tools
    ]

    unsupported_intents = [
        intent for intent in intents
        if intent not in allowed_tools
    ]

    if not supported_intents:
        if plan["unsupported"] and not plan["steps"]:
            return ["unsupported"]

        raise ValueError("No supported intents found")

    if plan["unsupported"]:
        raise ValueError("Supported intent cannot have an unsupported plan")

    allowed_tools_for_plan = set()

    for intent in supported_intents:
        allowed_tools_for_plan.update(allowed_tools[intent])

    for step in plan["steps"]:
        if step["tool"] not in allowed_tools_for_plan:
            raise ValueError(f"Tool '{step['tool']}' is not allowed for intents '{intents}'")

        if step["tool"] == "get_weather_by_city":
            city = step["arguments"]["city"]

            if city.lower() not in user_input.lower():
                raise ValueError(
                    f"Weather requested for '{city}', but that city was not mentioned in the user request"
                )    
            
    return unsupported_intents
            
def generate_validated_plan(user_input, conversation_history, tool_result_history):
    max_retries = 2

    intents = classify_intent(
        user_input,
        conversation_history,
        tool_result_history
    )

    plan = generate_execution_plan(
        user_input,
        conversation_history,
        tool_result_history
    )

    # print("Classified intents:", intents)
    # print("Generated plan:", plan)
    
    for attempt in range(max_retries + 1):

        try:
            validate_plan_structure(plan)
            unsupported_operations = validate_plan_intent(user_input, intents, plan)

            return {
                "plan": plan,
                "unsupported_operations": unsupported_operations
            }

        except ValueError as error:
            logger.warning("Plan validation failed: %s", error)

            if attempt == max_retries:
                raise

            plan = correct_execution_plan(
                user_input,
                intents,
                plan,
                error
            )
