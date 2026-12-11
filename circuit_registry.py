from circuit_breaker import CircuitBreaker

circuit_breakers = {
    "get_weather_by_city": CircuitBreaker()
}