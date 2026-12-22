import logging
import random
import time

from circuit_breaker import CircuitState
from circuit_registry import circuit_breakers
from config import CIRCUIT_BREAKER_FAILURE_MODE, MAX_STEP_RETRIES
from exceptions import (
    TransientToolError,
    ExecutionTimeoutError,
    CircuitOpenError
)
from tools import get_weather_by_city, calculator, convert_temperature
from schemas import TOOL_VALIDATION_SCHEMAS

from execution.argument_resolver import resolve_arguments
from execution.validators import (
    normalize_arguments,
    validate_arguments,
    validate_tool_result
)

logger = logging.getLogger(__name__)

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

    for attempt in range(MAX_STEP_RETRIES + 1):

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

            if attempt == MAX_STEP_RETRIES:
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

