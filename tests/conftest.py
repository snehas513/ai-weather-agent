import pytest

from database.connection import TestSessionLocal, test_engine
from database.models import Base
import database.repository as repository
from circuit_breaker import CircuitState
from circuit_registry import circuit_breakers

@pytest.fixture(autouse=True)
def use_test_database(monkeypatch):
    if TestSessionLocal is None:
        pytest.fail("TEST_DATABASE_URL is not configured")

    monkeypatch.setattr(
        repository,
        "SessionLocal",
        TestSessionLocal
    )

    Base.metadata.drop_all(bind=test_engine)
    Base.metadata.create_all(bind=test_engine)

@pytest.fixture(autouse=True)
def reset_circuit_breakers():
    for breaker in circuit_breakers.values():
        with breaker.lock:
            breaker.state = CircuitState.CLOSED
            breaker.failure_count = 0
            breaker.opened_at = None
            breaker.half_open_request_in_progress = False