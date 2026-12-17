
import logging
import random
import time

from circuit_breaker import CircuitState
from circuit_registry import circuit_breakers
from config import CIRCUIT_BREAKER_FAILURE_MODE, MAX_RETRIES
from exceptions import (
    TransientToolError,
    ExecutionTimeoutError,
    CircuitOpenError,
    InvalidToolResultError
)
from tools import get_weather_by_city, calculator, convert_temperature
from schemas import TOOL_VALIDATION_SCHEMAS

logger = logging.getLogger(__name__)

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


def execute_step(step, results, deadline):
    step_id = step["id"]
    tool_name = step["tool"]
    arguments = step["arguments"]

    resolved_arguments = resolve_arguments(arguments, results)

    if tool_name not in TOOL_VALIDATION_SCHEMAS:
        raise ValueError(f"Unknown tool: {tool_name}")

    normalized_arguments = normalize_arguments(resolved_arguments, tool_name)

    validate_arguments(normalized_arguments, tool_name)
    breaker = circuit_breakers.get(tool_name)

    if breaker and not breaker.allow_request():
        raise CircuitOpenError("Circuit is OPEN. Request rejected.")

    is_half_open_probe = (
        breaker is not None and breaker.get_state() == CircuitState.HALF_OPEN
    )

    for attempt in range(MAX_RETRIES + 1):

        remaining = deadline - time.monotonic()

        if remaining <= 0:
            if is_half_open_probe:
                breaker.record_failure()
            elif (
                breaker
                and attempt > 0
                and CIRCUIT_BREAKER_FAILURE_MODE == "execution"
            ):
                breaker.record_failure()

            raise ExecutionTimeoutError("Execution deadline exceeded")

        try:
            if tool_name == "get_weather_by_city":
                result = get_weather_by_city(**normalized_arguments, deadline=deadline)

            elif tool_name == "calculator":
                result = calculator(**normalized_arguments)

            elif tool_name == "convert_temperature":
                result = convert_temperature(**normalized_arguments)

            else:
                raise ValueError(f"Unknown tool: {tool_name}")

            validate_tool_result(result, tool_name)

            if not result["success"]:
                raise ValueError(result["error"])

            if breaker:
                breaker.record_success()

            break  # Exit retry loop after success

        except TransientToolError as error:
            logger.warning("Step execution failed: %s", error)

            if breaker:
                if is_half_open_probe:
                    breaker.record_failure()
                    raise

                if CIRCUIT_BREAKER_FAILURE_MODE == "attempt":
                    circuit_opened = breaker.record_failure()

                    if circuit_opened:
                        raise CircuitOpenError(
                            "Circuit opened after reaching failure threshold."
                        ) from error

            if attempt == MAX_RETRIES:
                if breaker and CIRCUIT_BREAKER_FAILURE_MODE == "execution":
                    breaker.record_failure()
                raise

            remaining = deadline - time.monotonic()

            if remaining <= 0:
                if breaker and CIRCUIT_BREAKER_FAILURE_MODE == "execution":
                    breaker.record_failure()

                raise ExecutionTimeoutError("Execution deadline exceeded")

            delay = random.uniform(0, 2 * (2 ** attempt))  # Full jitter

            if delay >= remaining:
                if breaker and CIRCUIT_BREAKER_FAILURE_MODE == "execution":
                    breaker.record_failure()

                raise ExecutionTimeoutError("Execution deadline exceeded")

            time.sleep(delay)

        except Exception:
            if is_half_open_probe:
                breaker.record_test_failure()
            raise

    results[step_id] = {
        "arguments": normalized_arguments,
        "result": result
    }
    return result


def execute_plan(steps, timeout=60):
    results = {}
    deadline = time.monotonic() + timeout

    for step in steps:
        try:
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                raise ExecutionTimeoutError("Execution deadline exceeded")

            execute_step(step, results, deadline)
            remaining = deadline - time.monotonic()

            if remaining <= 0:
                raise ExecutionTimeoutError("Execution deadline exceeded")

        except Exception as e:
            logger.error("Plan execution failed: %s", e)

            return {
                "success": False,
                "error": str(e),
                "failed_step": step["id"],
                "results": results
            }

    return {
        "success": True,
        "results": results
    }
