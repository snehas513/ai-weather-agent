from schemas import TOOL_VALIDATION_SCHEMAS
from exceptions import InvalidToolResultError


def normalize_arguments(arguments, tool_name):
    schema = TOOL_VALIDATION_SCHEMAS[tool_name]["arguments"]
    normalization = schema.get("normalization", {})

    normalized = {}

    for key, value in arguments.items():
        if key in normalization and isinstance(value, str):
            normalized[key] = normalization[key].get(value.lower(), value)
        else:
            normalized[key] = value

    return normalized


def validate_arguments(arguments, tool_name):
    schema = TOOL_VALIDATION_SCHEMAS[tool_name]["arguments"]

    expected_types = schema.get("expected_types", {})
    allowed_values = schema.get("allowed_values", {})

    for key, expected_type in expected_types.items():
        if key not in arguments:
            raise ValueError(f"Missing argument: {key}")

        value = arguments[key]

        if not isinstance(value, expected_type):
            raise ValueError(
                f"Invalid argument '{key}': expected {expected_type}"
            )

        if isinstance(value, bool) and (
            expected_type is int
            or (isinstance(expected_type, tuple) and int in expected_type)
        ):
            raise ValueError(f"Invalid argument '{key}': boolean is not allowed")

        if key in allowed_values and arguments[key] not in allowed_values[key]:
            raise ValueError(f"Invalid value for argument '{key}': {arguments[key]}")

    return True


def validate_tool_result(result, tool_name):

    if not isinstance(result, dict):
        raise InvalidToolResultError(
            f"Invalid response from {tool_name}: expected a dictionary"
        )

    if "success" not in result or not isinstance(result["success"], bool):
        raise InvalidToolResultError(
            f"Invalid response from {tool_name}: missing or invalid 'success' field"
        )

    if result["success"] is False:
        if not isinstance(result.get("error"), str) or not result["error"].strip():
            raise InvalidToolResultError(
                f"Invalid error response from {tool_name}"
            )

        return True

    schema = TOOL_VALIDATION_SCHEMAS[tool_name]["result"]

    payload = result.get("result")

    if not isinstance(payload, schema["result_type"]):
        raise InvalidToolResultError(
            f"Invalid result from {tool_name}: expected {schema['result_type']}"
        )

    result_fields = schema.get("result_fields", {})

    for field, expected_type in result_fields.items():
        if field not in payload:
            raise InvalidToolResultError(
                f"Invalid result from {tool_name}: missing field '{field}'"
            )

        value = payload[field]

        if isinstance(expected_type, dict):
            if not isinstance(value, dict):
                raise InvalidToolResultError(
                    f"Invalid result from {tool_name}: field '{field}' must be a dictionary"
                )

            for nested_field, nested_type in expected_type.items():
                if nested_field not in value:
                    raise InvalidToolResultError(
                        f"Invalid result from {tool_name}: "
                        f"missing field '{field}.{nested_field}'"
                    )

                nested_value = value[nested_field]

                if not isinstance(nested_value, nested_type) or (
                    isinstance(nested_value, bool)
                    and (
                        nested_type is int
                        or (
                            isinstance(nested_type, tuple)
                            and int in nested_type
                        )
                    )
                ):
                    raise InvalidToolResultError(
                        f"Invalid result from {tool_name}: "
                        f"invalid field '{field}.{nested_field}'"
                    )

        elif not isinstance(value, expected_type) or (
            isinstance(value, bool)
            and (
                expected_type is int
                or (
                    isinstance(expected_type, tuple)
                    and int in expected_type
                )
            )
        ):
            raise InvalidToolResultError(
                f"Invalid result from {tool_name}: invalid field '{field}'"
            )

    return True


