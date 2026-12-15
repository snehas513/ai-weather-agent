import threading
import time
from enum import Enum

class CircuitState(Enum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"

class CircuitBreaker:
    def __init__(self, failure_threshold=3, recovery_timeout=30):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.opened_at = None

        self.half_open_request_in_progress = False

        self.lock = threading.Lock()

    def get_state(self):
        with self.lock:
            return self.state

    def open_circuit(self):
        with self.lock:
            self._open_circuit()

    def _open_circuit(self):
        self.state = CircuitState.OPEN
        self.opened_at = time.monotonic()
        self.half_open_request_in_progress = False

    def allow_request(self):
        with self.lock:

            if self.state == CircuitState.OPEN:
                elapsed = time.monotonic() - self.opened_at

                if elapsed >= self.recovery_timeout:
                    self.state = CircuitState.HALF_OPEN
                    self.half_open_request_in_progress = True
                    return True

                return False

            elif self.state == CircuitState.HALF_OPEN:
                if self.half_open_request_in_progress:
                    return False

                self.half_open_request_in_progress = True

        return True
    
    def record_success(self):
        with self.lock:
            self.failure_count = 0

            if self.state == CircuitState.HALF_OPEN:
                self.state = CircuitState.CLOSED
                self.half_open_request_in_progress = False
                self.opened_at = None

    def record_failure(self):
        with self.lock:
            if self.state == CircuitState.CLOSED:
                
                self.failure_count += 1

                if self.failure_count >= self.failure_threshold:
                    self._open_circuit()

            elif self.state == CircuitState.HALF_OPEN:
                self._open_circuit()

            return self.state == CircuitState.OPEN        

    def record_test_failure(self):
        with self.lock:
            if self.state == CircuitState.HALF_OPEN:
                self._open_circuit()