from llm import generate_execution_plan, correct_execution_plan, classify_intent
import logging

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

def validate_plan_intent(intent, plan):

    allowed_tools = {
        "weather": {"get_weather_by_city"},
        "calculation": {"calculator"},
        "temperature_conversion": {"convert_temperature"}
    }

    if intent == "unsupported":
        if plan["unsupported"] and not plan["steps"]:
            return True

        raise ValueError("Unsupported intent cannot have execution steps")
    
    if intent not in allowed_tools:
            raise ValueError(f"Unknown intent: {intent}")

    if plan["unsupported"]:
        raise ValueError("Supported intent cannot have an unsupported plan")
    
    for step in plan["steps"]:
        if step["tool"] not in allowed_tools[intent]:
            raise ValueError(f"Tool '{step['tool']}' is not allowed for intent '{intent}'")

    return True
        
def generate_validated_plan(user_input, conversation_history, tool_result_history):
    max_retries = 2

    intent = classify_intent(
        user_input,
        conversation_history,
        tool_result_history
    )

    plan = generate_execution_plan(
        user_input,
        conversation_history,
        tool_result_history
    )
    
    for attempt in range(max_retries + 1):

        try:
            validate_plan_structure(plan)
            validate_plan_intent(intent, plan)
            return plan

        except ValueError as error:
            logger.warning("Plan validation failed: %s", error)

            if attempt == max_retries:
                raise

            plan = correct_execution_plan(
                user_input,
                intent,
                plan,
                error
            )
