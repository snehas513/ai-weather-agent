import threading
import time

import pytest
from unittest.mock import patch

from circuit_breaker import CircuitState
from circuit_registry import circuit_breakers
from config import CIRCUIT_BREAKER_FAILURE_MODE
from exceptions import (
    CircuitOpenError,
    ExecutionTimeoutError,
    TransientToolError,
)
from execution import execute_step

breaker = circuit_breakers["get_weather_by_city"]

@pytest.fixture(autouse=True)
def reset_breaker():
    original_recovery_timeout = breaker.recovery_timeout

    breaker.state = CircuitState.CLOSED
    breaker.failure_count = 0
    breaker.opened_at = None
    breaker.half_open_request_in_progress = False
    breaker.recovery_timeout = 1

    yield

    breaker.state = CircuitState.CLOSED
    breaker.failure_count = 0
    breaker.opened_at = None
    breaker.half_open_request_in_progress = False
    breaker.recovery_timeout = original_recovery_timeout

step = {
    "id": "step_1",
    "tool": "get_weather_by_city",
    "arguments": {
        "city": "Bengaluru"
    }
}

def test_concurrent_requests():
    breaker.open_circuit()
    time.sleep(breaker.recovery_timeout + 0.1)

    results = []

    def make_request():
        results.append(breaker.allow_request())

    thread_a = threading.Thread(target=make_request)
    thread_b = threading.Thread(target=make_request)

    thread_a.start()
    thread_b.start()

    thread_a.join()
    thread_b.join()

    assert results.count(True) == 1
    assert results.count(False) == 1
    assert breaker.half_open_request_in_progress is True

def test_expired_deadline():
    breaker.open_circuit()
    breaker.state = CircuitState.HALF_OPEN
    breaker.half_open_request_in_progress = False

    deadline = time.monotonic() - 1

    with pytest.raises(ExecutionTimeoutError):
        execute_step(step, {}, deadline)

    assert breaker.state == CircuitState.OPEN
    assert breaker.half_open_request_in_progress is False

def test_successful_recovery():
    breaker.open_circuit()
    breaker.state = CircuitState.HALF_OPEN
    breaker.half_open_request_in_progress = False

    expected_result = {
        "success": True,
        "result": {
            "city": "Bengaluru",
            "time": "2026-12-17T10:00",
            "temperature": {"value": 25, "unit": "°C"},
            "humidity": {"value": 60, "unit": "%"},
            "wind_speed": {"value": 10, "unit": "km/h"}
        }
    }

    with patch("execution.step_executor.get_weather_by_city", return_value=expected_result):
        result = execute_step(step, {}, time.monotonic() + 60)

    assert result == expected_result
    assert breaker.state == CircuitState.CLOSED
    assert breaker.failure_count == 0
    assert breaker.half_open_request_in_progress is False

def test_consecutive_transient_failures():
    with patch("execution.step_executor.time.sleep"):
        with patch(
            "execution.step_executor.get_weather_by_city",
            side_effect=TransientToolError(
                "Simulated weather service failure"
            )
        ):
            if CIRCUIT_BREAKER_FAILURE_MODE == "attempt":
                with pytest.raises(CircuitOpenError):
                    execute_step(step, {}, time.monotonic() + 60)

                assert breaker.failure_count == 3

            else:
                for _ in range(3):
                    with pytest.raises(TransientToolError):
                        execute_step(step, {}, time.monotonic() + 60)

                assert breaker.failure_count == 3

    assert breaker.state == CircuitState.OPEN