from circuit_breaker import CircuitBreaker
from config import (
    CIRCUIT_BREAKER_FAILURE_THRESHOLD,
    CIRCUIT_BREAKER_RECOVERY_TIMEOUT
)


circuit_breakers = {
    "get_weather_by_city": CircuitBreaker(
        failure_threshold=CIRCUIT_BREAKER_FAILURE_THRESHOLD,
        recovery_timeout=CIRCUIT_BREAKER_RECOVERY_TIMEOUT
    )
}