from tools import get_weather_by_city, calculator, convert_temperature

calculator_argument_types = {
    "a": (int, float),
    "b": (int, float),
    "operation": str
}

def validate_arguments(arguments, expected_types):
    for key, expected_type in expected_types.items():
        if key not in arguments:
            raise ValueError(f"Missing argument: {key}")

        value = arguments[key]

        if not isinstance(value, expected_type):
            raise ValueError(
                f"Invalid argument '{key}': expected {expected_type}"
            )

    return True

def resolve_argument(value, results):
    if isinstance(value, dict) and "from_step" in value:
        step_id = value["from_step"]

        if step_id not in results:
            raise ValueError(f"Step result not available: {step_id}")

        return results[step_id]

    return value

def resolve_arguments(arguments, results):
    resolved = {}

    for key, value in arguments.items():
        resolved[key] = resolve_argument(value, results)

    return resolved

def execute_step(step, results):
    step_id = step["id"]
    tool_name = step["tool"]
    arguments = step["arguments"]

    resolved_arguments = resolve_arguments(arguments, results)
    
    if tool_name == "get_weather_by_city":
        result = get_weather_by_city(**resolved_arguments)

    elif tool_name == "calculator":
        validate_arguments(resolved_arguments, calculator_argument_types)

        result = calculator(**resolved_arguments)

    elif tool_name == "convert_temperature":
        result = convert_temperature(**resolved_arguments)

    else:
        raise ValueError(f"Unknown tool: {tool_name}")

    results[step_id] = result

    return result

def execute_plan(steps):
    results = {}

    for step in steps:
        execute_step(step, results)

    return results