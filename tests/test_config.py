import config
from config import get_int_env
import pytest
import importlib

@pytest.mark.parametrize(
    "setting",
    [
        "MAX_LLM_RETRIES",
        "MAX_PLAN_CORRECTIONS",
        "MAX_STEP_RETRIES",
    ],
)
def test_get_int_env_valid_value(monkeypatch, setting):
    monkeypatch.setenv(setting, "5")

    result = get_int_env(setting, 2)

    assert result == 5

@pytest.mark.parametrize(
    "setting",
    [
        "MAX_LLM_RETRIES",
        "MAX_PLAN_CORRECTIONS",
        "MAX_STEP_RETRIES",
    ],
)
def test_get_int_env_invalid_value(monkeypatch, setting):
    monkeypatch.setenv(setting, "abc")

    with pytest.raises(
        ValueError,
        match=f"Invalid value for {setting}"
    ):
        get_int_env(setting, 2)

@pytest.mark.parametrize(
    "setting",
    [
        "MAX_LLM_RETRIES",
        "MAX_PLAN_CORRECTIONS",
        "MAX_STEP_RETRIES",
    ],
)
def test_get_int_env_uses_default(monkeypatch, setting):
    monkeypatch.delenv(setting, raising=False)

    result = get_int_env(setting, 2)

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

@pytest.mark.parametrize(
    "setting",
    [
        "MAX_LLM_RETRIES",
        "MAX_PLAN_CORRECTIONS",
        "MAX_STEP_RETRIES",
    ],
)
def test_negative_max_retries(monkeypatch, setting):
    monkeypatch.setenv(setting, "-1")

    with pytest.raises(
        ValueError,
        match=f"{setting} cannot be negative"
    ):
        importlib.reload(config)
