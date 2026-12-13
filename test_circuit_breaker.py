import threading
import time

from circuit_registry import circuit_breakers
from exceptions import ExecutionTimeoutError, TransientToolError, CircuitOpenError
from execution import execute_step
from circuit_breaker import CircuitState
import execution


breaker = circuit_breakers["get_weather_by_city"]
breaker.recovery_timeout = 1

step = {
    "id": "step_1",
    "tool": "get_weather_by_city",
    "arguments": {
        "city": "Bengaluru"
    }
}


def print_breaker_state():
    print(f"Circuit state: {breaker.state}")
    print(f"Failure count: {breaker.failure_count}")
    print(
        f"Half-open request in progress: "
        f"{breaker.half_open_request_in_progress}"
    )


def test_concurrent_requests():
    print("\n=== Test 1: Concurrent HALF_OPEN requests ===")

    breaker.open_circuit()
    time.sleep(breaker.recovery_timeout + 0.1)

    def make_request(name):
        allowed = breaker.allow_request()
        print(f"{name}: Request allowed = {allowed}")

    thread_a = threading.Thread(
        target=make_request, args=("Request A",)
    )
    thread_b = threading.Thread(
        target=make_request, args=("Request B",)
    )

    thread_a.start()
    thread_b.start()

    thread_a.join()
    thread_b.join()

    print_breaker_state()


def test_expired_deadline():
    print("\n=== Test 2: Deadline expires in HALF_OPEN ===")

    breaker.open_circuit()
    time.sleep(breaker.recovery_timeout + 0.1)

    deadline = time.monotonic() - 1

    try:
        execute_step(step, {}, deadline)
    except ExecutionTimeoutError as error:
        print(f"Expected exception: {error}")

    print_breaker_state()


def test_successful_recovery():
    print("\n=== Test 3: Successful HALF_OPEN request ===")

    breaker.open_circuit()
    time.sleep(breaker.recovery_timeout + 0.1)

    deadline = time.monotonic() + 60

    try:
        result = execute_step(step, {}, deadline)
        print(f"Tool result: {result}")
    except Exception as error:
        print(f"Tool execution failed: {error}")

    print_breaker_state()

def simulate_transient_failure(**kwargs):
    raise TransientToolError("Simulated weather service failure")

def test_consecutive_transient_failures():
    print("\n=== Test 4: Three consecutive transient failures ===")

    breaker.state = CircuitState.CLOSED
    breaker.failure_count = 0
    breaker.opened_at = None

    for attempt in range(3):
        try:
            execute_step(step, {}, time.monotonic() + 60)

        except CircuitOpenError as error:
          print(f"Call {attempt + 1}: Circuit opened: {error}")
          break

        except TransientToolError as error:
            print(f"Call {attempt + 1}: {error}")

        print(f"Failure count: {breaker.failure_count}")
        print(f"Circuit state: {breaker.state}")

    print_breaker_state()

if __name__ == "__main__":
    test_concurrent_requests()
    test_expired_deadline()
    test_successful_recovery()

    execution.get_weather_by_city = simulate_transient_failure
    test_consecutive_transient_failures()