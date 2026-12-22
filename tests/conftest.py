import pytest

from database.connection import TestSessionLocal, test_engine
from database.models import Base
import database.repository as repository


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