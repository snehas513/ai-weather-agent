def resolve_argument(value, results):
    if isinstance(value, dict) and "from_step" in value:
        step_id = value["from_step"]

        if step_id not in results:
            raise ValueError(f"Step result not available: {step_id}")

        result = results[step_id]["result"]["result"]

        if isinstance(result, dict) and "value" in result:
            return result["value"]

        return result

    return value


def resolve_arguments(arguments, results):
    resolved = {}

    for key, value in arguments.items():
        resolved[key] = resolve_argument(value, results)

    return resolved

