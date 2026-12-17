import config
from config import get_int_env
import pytest
import importlib

def test_get_int_env_valid_value(monkeypatch):
    monkeypatch.setenv("MAX_RETRIES", "5")

    result = get_int_env("MAX_RETRIES", 2)

    assert result == 5

def test_get_int_env_invalid_value(monkeypatch):
    monkeypatch.setenv("MAX_RETRIES", "abc")

    with pytest.raises(
        ValueError,
        match="Invalid value for MAX_RETRIES"
    ):
        get_int_env("MAX_RETRIES", 2)

def test_get_int_env_uses_default(monkeypatch):
    monkeypatch.delenv("MAX_RETRIES", raising=False)

    result = get_int_env("MAX_RETRIES", 2)

    assert result == 2

def test_invalid_circuit_breaker_failure_mode(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_MODE", "invalid")

    with pytest.raises(
        ValueError,
        match="CIRCUIT_BREAKER_FAILURE_MODE must be"
    ):
        importlib.reload(config)

def test_invalid_circuit_breaker_failure_threshold(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", "0")

    with pytest.raises(
        ValueError,
        match="CIRCUIT_BREAKER_FAILURE_THRESHOLD must be greater than 0"
    ):
        importlib.reload(config)


def test_invalid_circuit_breaker_recovery_timeout(monkeypatch):
    monkeypatch.setenv("CIRCUIT_BREAKER_RECOVERY_TIMEOUT", "0")

    with pytest.raises(
        ValueError,
        match="CIRCUIT_BREAKER_RECOVERY_TIMEOUT must be greater than 0"
    ):
        importlib.reload(config)


def test_negative_max_retries(monkeypatch):
    monkeypatch.setenv("MAX_RETRIES", "-1")

    with pytest.raises(
        ValueError,
        match="MAX_RETRIES cannot be negative"
    ):
        importlib.reload(config)
