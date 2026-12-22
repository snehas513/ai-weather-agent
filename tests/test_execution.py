from execution import (
    resolve_argument, 
    resolve_arguments, 
    normalize_arguments, 
    validate_arguments, 
    execute_step, 
    execute_plan,
    validate_tool_result,
    get_step_dependencies,
    get_ready_steps,
    execute_steps_concurrently
)

import pytest
from exceptions import (
    TransientToolError, 
    ExecutionTimeoutError, 
    PermanentToolError, 
    CircuitOpenError, 
    InvalidToolResultError
)

import time
from unittest.mock import patch, MagicMock

def test_resolve_arguments_without_dependencies():
    arguments = {'a': 23, 'b': 4, 'operation': 'subtract'}
    result = resolve_arguments(arguments, {})

    assert result["operation"] == "subtract"
    assert result["a"] == 23
    assert result["b"] == 4

def test_resolve_arguments_with_dependency():
    arguments = {'a': {'from_step': 'step_1'}, 'b': 6, 'operation': 'add'}
    results = {
        "step_1": {
            "arguments": {"a": 10, "b": 9, "operation": "add"},
            "result": {"success": True, "result": 19}
        }
    }

    result = resolve_arguments(arguments, results)
    
    assert result["operation"] == "add"
    assert result["a"] == 19
    assert result["b"] == 6

def test_resolve_arguments_missing_dependency():
    arguments = {'a': {'from_step': 'step_1'}, 'b': 6, 'operation': 'add'}
    results = {}

    with pytest.raises(ValueError):
        resolve_arguments(arguments, results)

def test_resolve_arguments_multiple_dependencies():
    arguments = {
        "a": {"from_step": "step_1"},
        "b": {"from_step": "step_2"},
        "operation": "add"
    }

    results = {
        "step_1": {
            "arguments": {"a": 10, "b": 9, "operation": "add"},
            "result": {"success": True, "result": 19}
        },
        "step_2": {
            "arguments": {"a": 3, "b": 3, "operation": "add"},
            "result": {"success": True, "result": 6}
        }
    }

    result = resolve_arguments(arguments, results)
   
    assert result["operation"] == "add"
    assert result["a"] == 19
    assert result["b"] == 6

def test_normalize_arguments_temperature_units():
    arguments = {'value': 100, 'from_unit': 'fahrenheit', 'to_unit': 'C'}
    tool_name = "convert_temperature"

    result = normalize_arguments(arguments, tool_name)
    
    assert result["value"] == 100
    assert result["from_unit"] == "fahrenheit"
    assert result["to_unit"] == "celsius"

def test_normalize_arguments_unknown_unit():
    arguments = {'value': 100, 'from_unit': 'rankine', 'to_unit': 'C'}
    tool_name = "convert_temperature"

    result = normalize_arguments(arguments, tool_name)
    
    assert result["value"] == 100
    assert result["from_unit"] == "rankine"
    assert result["to_unit"] == "celsius"

def test_normalize_arguments_calculator():
    arguments = {
        "a": 23,
        "b": 4,
        "operation": "add"
    }
    tool_name = "calculator"

    result = normalize_arguments(arguments, tool_name)
    
    assert result == arguments

def test_validate_arguments_missing_argument():
    arguments = {
        "b": 4,
        "operation": "add"
    }
    tool_name = "calculator"

    with pytest.raises(ValueError):
        validate_arguments(arguments, tool_name)

def test_validate_arguments_invalid_argument():
    arguments = {
        "a": "10",
        "b": 4,
        "operation": "add"
    }
    tool_name = "calculator"

    with pytest.raises(ValueError):
        validate_arguments(arguments, tool_name)

def test_validate_arguments_boolean_value():
    arguments = {
        "a": True,
        "b": 4,
        "operation": "add"
    }
    tool_name = "calculator"

    with pytest.raises(ValueError):
        validate_arguments(arguments, tool_name)

def test_validate_arguments_boolean_value_for_convert_temperature():
    arguments = {'value': False, 'from_unit': 'fahrenheit', 'to_unit': 'C'}
    tool_name = "convert_temperature"

    with pytest.raises(ValueError):
        validate_arguments(arguments, tool_name)


def test_validate_arguments_invalid_allowed_values():
    arguments = {
        "a": 10,
        "b": 4,
        "operation": "modulus"
    }
    tool_name = "calculator"

    with pytest.raises(ValueError):
        validate_arguments(arguments, tool_name)

def test_validate_arguments_calculator_valid():
    arguments = {
        "a": 10,
        "b": 4,
        "operation": "add"
    }

    result = validate_arguments(
        arguments, "calculator"
    )

    assert result is True

def test_execute_step_calculator_success():
    step = {
        "id": "step_1",
        "tool": "calculator",
        "arguments": {
            "a": 10,
            "b": 5,
            "operation": "add"
        }
    }

    results = {}

    expected_result = {"success": True, "result": 15}

    result = execute_step(step, results, deadline=time.monotonic() + 10)

    assert result == expected_result
    assert results["step_1"] == {
        "arguments": {
            "a": 10,
            "b": 5,
            "operation": "add"
        },
        "result": expected_result
    }

def test_execute_step_unknown_tool():
    step = {
        "id": "step_1",
        "tool": "unknown",
        "arguments": {
            "a": 10,
            "b": 5,
            "operation": "add"
        }
    }

    results = {}

    with pytest.raises(ValueError):
        execute_step(step, results, deadline=time.monotonic() + 10)

def test_execute_step_invalid_arguments():
    step = {
        "id": "step_1",
        "tool": "calculator",
        "arguments": {
            "a": "10",
            "b": 5,
            "operation": "add"
        }
    }

    results = {}

    with pytest.raises(ValueError):
        execute_step(step, results, deadline=time.monotonic() + 10)

def test_execute_step_circuit_open():
    step = {
        "id": "step_1",
        "tool": "get_weather_by_city",
        "arguments": {"city": "Bengaluru"}
    }

    results = {}
    tool_name = "get_weather_by_city"
    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = False

    with patch("execution.step_executor.circuit_breakers", {
            tool_name: mock_breaker
        }):
            with pytest.raises(CircuitOpenError):
                execute_step(step, results, deadline=time.monotonic() + 10)

            mock_breaker.allow_request.assert_called_once()

def test_execute_step_weather_success():
    step = {
        "id": "step_1",
        "tool": "get_weather_by_city",
        "arguments": {"city": "Bengaluru"}
    }

    results = {}
    tool_name = "get_weather_by_city"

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

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True

    with patch("execution.step_executor.circuit_breakers", {
        tool_name: mock_breaker
    }):
        with patch("execution.step_executor.get_weather_by_city") as mock_weather:
            mock_weather.return_value = expected_result
            result = execute_step(step, results, deadline=time.monotonic() + 10)
            
            assert result == expected_result
            assert results["step_1"]["result"] == expected_result

        mock_breaker.allow_request.assert_called_once()
        mock_breaker.record_success.assert_called_once()
            
def test_execute_step_weather_failure():
    step = {
        "id": "step_1",
        "tool": "get_weather_by_city",
        "arguments": {"city": "Bengaluru"}
    }

    results = {}
    tool_name = "get_weather_by_city"

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True
    mock_breaker.record_failure.return_value = False

    with patch("execution.step_executor.CIRCUIT_BREAKER_FAILURE_MODE", "attempt"):
        with patch("execution.step_executor.circuit_breakers", {
            tool_name: mock_breaker
        }):
            with patch("execution.step_executor.get_weather_by_city",
                side_effect=TransientToolError("Weather service unavailable")) as mock_weather:

                with patch("execution.step_executor.time.sleep"):
                    with pytest.raises(TransientToolError):
                        execute_step(step, results, deadline=time.monotonic() + 10)

                assert mock_weather.call_count == 3

            mock_breaker.allow_request.assert_called_once()
            assert mock_breaker.record_failure.call_count == 3
            
def test_execute_step_weather_retry_succeeds():
    step = {
        "id": "step_1",
        "tool": "get_weather_by_city",
        "arguments": {"city": "Bengaluru"}
    }

    results = {}
    tool_name = "get_weather_by_city"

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

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True
    mock_breaker.record_failure.return_value = False
    with patch("execution.step_executor.circuit_breakers", {
        tool_name: mock_breaker
    }):
        with patch("execution.step_executor.get_weather_by_city",
            side_effect=[
                TransientToolError("Weather service unavailable"), 
                expected_result
            ]) as mock_weather:

            with patch("execution.step_executor.time.sleep"):
                result = execute_step(step, results, deadline=time.monotonic() + 10)

                assert result == expected_result
                assert results["step_1"]["result"] == expected_result

            assert mock_weather.call_count == 2

        mock_breaker.allow_request.assert_called_once()
        mock_breaker.record_success.assert_called_once()
            
def test_execute_step_weather_returns_failure():
    step = {
        "id": "step_1",
        "tool": "get_weather_by_city",
        "arguments": {"city": "Bengaluru"}
    }

    results = {}
    tool_name = "get_weather_by_city"

    expected_result = {
        "success": False,
        "error": "City not found"
    }

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True

    with patch("execution.step_executor.circuit_breakers", {
        tool_name: mock_breaker
    }):
        with patch("execution.step_executor.get_weather_by_city") as mock_weather:
            mock_weather.return_value = expected_result

            with pytest.raises(ValueError, match="City not found"):
                execute_step(step, results, deadline=time.monotonic() + 10)

            mock_weather.assert_called_once()
            mock_breaker.record_success.assert_not_called()            

def test_execute_step_temperature_conversion_success():
    step = {
        "id": "step_1",
        "tool": "convert_temperature",
        "arguments": {"value": 100, "from_unit": "celsius", "to_unit": "fahrenheit"}
    }

    results = {}
    tool_name = "convert_temperature"

    expected_result = {
        "success": True,
        "result": {
            "value": 212.0,
            "unit": "fahrenheit"
        }
    }

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True

    with patch("execution.step_executor.circuit_breakers", {
        tool_name: mock_breaker
    }):
        with patch("execution.step_executor.convert_temperature") as mock_convert_temperature:
            mock_convert_temperature.return_value = expected_result
            result = execute_step(step, results, deadline=time.monotonic() + 10)
            
            assert result == expected_result
            assert results["step_1"]["result"] == expected_result

        mock_convert_temperature.assert_called_once()
            
def test_execute_plan_success():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": 20,
                "b": 3,
                "operation": "multiply"
            }
        }
    ]

    expected_results = {
        "success": True,
        "results": {
            "step_1": {
                "arguments": {
                    "a": 10,
                    "b": 5,
                    "operation": "add"
                },
                "result": {"success": True, "result": 15}
            },
            "step_2": {
                "arguments": {
                    "a": 20,
                    "b": 3,
                    "operation": "multiply"
                },
                "result": {"success": True, "result": 60}
            }
        },
        "failed_steps": {}, 
        "skipped_steps": {}
    }

    result = execute_plan(steps)
    
    assert result["success"] is True

    assert result == expected_results

def test_execute_plan_multiple_dependency_steps():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 3,
                "operation": "multiply"
            }
        }
    ]

    expected_results = {
        "success": True,
        "results": {
            "step_1": {
                "arguments": {
                    "a": 10,
                    "b": 5,
                    "operation": "add"
                },
                "result": {"success": True, "result": 15}
            },
            "step_2": {
                "arguments": {
                    "a": 15,
                    "b": 3,
                    "operation": "multiply"
                },
                "result": {"success": True, "result": 45}
            }
        },
        "failed_steps": {}, 
        "skipped_steps": {}
    }

    result = execute_plan(steps)

    assert result["success"] is True
    assert result == expected_results

def test_execute_plan_step_failure():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 0,
                "operation": "divide"
            }
        }
    ]

    expected_results = {
        "success": False,
        "results": {
            "step_1": {
                "arguments": {
                    "a": 10,
                    "b": 5,
                    "operation": "add"
                },
                "result": {"success": True, "result": 15}
            }
        },
        "failed_steps": {"step_2": "Cannot divide by zero"}, 
        "skipped_steps": {}
    }

    result = execute_plan(steps)
    
    assert result["success"] is False
    
    assert result == expected_results

def test_execute_plan_timeout_before_first_step():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 0,
                "operation": "divide"
            }
        }
    ]

    expected_results = {
        'success': False, 
        'failed_steps': {'step_1': 'Execution deadline exceeded'}, 
        'results': {},
        'skipped_steps': {'step_2': {'reason': 'Dependency failed', 'failed_dependencies': ['step_1']}}
    }

    result = execute_plan(steps, timeout=0)
    assert result["success"] is False
    
    assert result == expected_results

def test_execute_plan_timeout_between_steps():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 3,
                "operation": "multiply"
            }
        }
    ]

    # with patch("execution.step_executor.time.monotonic", side_effect=[100, 101, 102, 103, 111]):
    #     result = execute_plan(steps, timeout=10)

    with patch(
    "execution.scheduler.time.monotonic",
        side_effect=[100, 101, 111]
    ):
        result = execute_plan(steps, timeout=10)

    assert result["success"] is False
    assert result["failed_steps"] == {'step_2': 'Execution deadline exceeded'}
    assert result["results"] == {
        "step_1": {
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            },
            "result": {"success": True, "result": 15}
        }
    }

def test_execute_plan_timeout_during_step():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 5,
                "operation": "add"
            }
        }
    ]

    with patch(
        "execution.scheduler.time.monotonic",
        side_effect=[100, 101, 102]
    ):
        with patch(
            "execution.step_executor.time.monotonic",
            side_effect=[100, 111]
        ):
            with patch("execution.step_executor.calculator") as mock_calculator:
                mock_calculator.return_value = {
                    "success": True,
                    "result": 15
                }

                result = execute_plan(steps, timeout=10)
                
                assert result["success"] is False
                assert result["failed_steps"] == {'step_1': 'Execution deadline exceeded'}
                assert result["results"] == {}

def test_normalize_arguments_non_string_unit():
    arguments = {
        "value": 25,
        "from_unit": 123,
        "to_unit": "fahrenheit"
    }

    normalized = normalize_arguments(arguments, "convert_temperature")

    assert normalized["from_unit"] == 123

    with pytest.raises(ValueError, match="Invalid argument 'from_unit'"):
        validate_arguments(normalized, "convert_temperature")

def test_resolve_argument_scalar_result():
    value = {"from_step": "step_1"}
    results = {
        "step_1": {
            "result": {
                "success": True,
                "result": 25
            }
        }
    }

    assert resolve_argument(value, results) == 25

def test_resolve_argument_dictionary_result():
    value = {"from_step": "step_1"}
    results = {
        "step_1": {
            "result": {
                "success": True,
                "result": {"value": 212.0, "unit": "fahrenheit"}
            }
        }
    }

    assert resolve_argument(value, results) == 212.0

def test_validate_tool_result_calculator_success():
    result = {
        "success": True,
        "result": 25
    }

    assert validate_tool_result(result, "calculator") is True

def test_validate_tool_result_rejects_missing_weather_field():
    result = {
        "success": True,
        "result": {
            "city": "Bengaluru",
            "time": "2026-12-17T10:00",
            "temperature": {"value": 25, "unit": "°C"},
            "humidity": {"value": 60, "unit": "%"}
        }
    }

    with pytest.raises(InvalidToolResultError):
        validate_tool_result(result, "get_weather_by_city")

def test_validate_tool_result_rejects_invalid_nested_type():
    result = {
        "success": True,
        "result": {
            "city": "Bengaluru",
            "time": "2026-12-17T10:00",
            "temperature": {"value": "25", "unit": "°C"},
            "humidity": {"value": 60, "unit": "%"},
            "wind_speed": {"value": 10, "unit": "km/h"}
        }
    }

    with pytest.raises(InvalidToolResultError):
        validate_tool_result(result, "get_weather_by_city")

def test_validate_tool_result_rejects_invalid_error_response():
    result = {
        "success": False,
        "error": ""
    }

    with pytest.raises(InvalidToolResultError):
        validate_tool_result(result, "calculator")

def test_validate_tool_result_rejects_invalid_success_type():
    result = {
        "success": "true",
        "result": 25
    }

    with pytest.raises(InvalidToolResultError):
        validate_tool_result(result, "calculator")

def test_execute_step_rejects_invalid_tool_result():
    step = {
        "id": "step_1",
        "tool": "calculator",
        "arguments": {
            "a": 10,
            "b": 5,
            "operation": "add"
        }
    }

    results = {}

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True

    with patch("execution.step_executor.circuit_breakers", {
        "calculator": mock_breaker
    }):
        with patch("execution.step_executor.calculator") as mock_calculator:
            mock_calculator.return_value = {
                "success": True,
                "result": "15"  # Invalid: expected a number
            }

            with pytest.raises(InvalidToolResultError):
                execute_step(step, results, time.time() + 30)

    assert "step_1" not in results

def test_execute_step_does_not_retry_invalid_tool_result():
    step = {
        "id": "step_1",
        "tool": "calculator",
        "arguments": {
            "a": 10,
            "b": 5,
            "operation": "add"
        }
    }

    results = {}

    mock_breaker = MagicMock()
    mock_breaker.allow_request.return_value = True

    with patch("execution.step_executor.circuit_breakers", {
        "calculator": mock_breaker
    }):
        with patch("execution.step_executor.calculator") as mock_calculator:
            mock_calculator.return_value = {
                "success": True,
                "result": "15"
            }

            with pytest.raises(InvalidToolResultError):
                execute_step(step, results, time.time() + 30)

    mock_calculator.assert_called_once()
    assert "step_1" not in results

def test_get_step_dependencies_empty():
    step = {
        "id": "step_1",
        "tool": "calculator",
        "arguments": {
            "a": 10,
            "b": 20,
            "operation": "add"
        }
    }

    assert get_step_dependencies(step) == set()

def test_get_step_dependencies_with_reference():
    step = {
        "id": "step_5",
        "tool": "convert_temperature",
        "arguments": {
            "value": {"from_step": "step_2"},
            "from_unit": "celsius",
            "to_unit": "fahrenheit"
        }
    }

    assert get_step_dependencies(step) == {"step_2"}

def test_get_ready_steps_independent_steps():
    steps = [
        {"id": "step_1", "arguments": {}},
        {"id": "step_2", "arguments": {}}
    ]

    ready = get_ready_steps(
        steps,
        completed_steps=set(),
        pending_steps={"step_1", "step_2"}
    )

    assert [step["id"] for step in ready] == ["step_1", "step_2"]

def test_get_ready_steps_waits_for_dependency():
    steps = [
        {"id": "step_1", "arguments": {}},
        {"id": "step_2", "arguments": {"value": {"from_step": "step_1"}}}
    ]

    ready = get_ready_steps(
        steps,
        completed_steps=set(),
        pending_steps={"step_1", "step_2"}
    )

    assert [step["id"] for step in ready] == ["step_1"]

def test_get_ready_steps_dependency_completed():
    steps = [
        {"id": "step_1", "arguments": {}},
        {"id": "step_2", "arguments": {"value": {"from_step": "step_1"}}}
    ]

    ready = get_ready_steps(
        steps,
        completed_steps={"step_1"},
        pending_steps={"step_2"}
    )

    assert [step["id"] for step in ready] == ["step_2"]

def test_execute_steps_concurrently_handles_success_and_failure():
    ready_steps = [
        {"id": "step_1", "tool": "calculator", "arguments": {}},
        {"id": "step_2", "tool": "calculator", "arguments": {}}
    ]

    def mock_execute_step(step, results, deadline):
        if step["id"] == "step_2":
            raise ValueError("Execution failed")

        results[step["id"]] = {
            "arguments": step["arguments"],
            "result": {"success": True, "result": 100}
        }

        return {"success": True, "result": 100}

    with patch(
        "execution.scheduler.execute_step",
        side_effect=mock_execute_step
    ):
        completed = execute_steps_concurrently(
            ready_steps,
            results={},
            deadline=9999999999
        )
    
    assert completed["step_1"]["success"] is True
    assert completed["step_1"]["result"]["result"] == 100

    assert completed["step_2"]["success"] is False
    assert completed["step_2"]["error"] == "Execution failed"

def test_execute_steps_concurrently_uses_isolated_results():
    ready_steps = [
        {"id": "step_1", "tool": "calculator", "arguments": {}},
        {"id": "step_2", "tool": "calculator", "arguments": {}}
    ]

    original_results = {}

    def mock_execute_step(step, results, deadline):
        results[step["id"]] = {"result": step["id"]}
        return step["id"]

    with patch(
        "execution.scheduler.execute_step",
        side_effect=mock_execute_step
    ):
        completed = execute_steps_concurrently(
            ready_steps,
            original_results,
            deadline=9999999999
        )

    assert original_results == {}

    assert completed["step_1"]["step_data"] == {
        "result": "step_1"
    }

    assert completed["step_2"]["step_data"] == {
        "result": "step_2"
    }

def test_execute_plan_transitive_dependency_failure():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 0,
                "operation": "divide"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 5,
                "operation": "multiply"
            }
        },
        {
            "id": "step_3",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_2"},
                "b": 10,
                "operation": "add"
            }
        },
        {
            "id": "step_4",
            "tool": "calculator",
            "arguments": {
                "a": 100,
                "b": 50,
                "operation": "add"
            }
        }
    ]

    result = execute_plan(steps)

    assert result["success"] is False

    assert result["failed_steps"] == {
        "step_1": "Cannot divide by zero"
    }

    assert "step_4" in result["results"]
    assert result["results"]["step_4"]["result"]["result"] == 150

    assert result["skipped_steps"] == {
        "step_2": {
            "reason": "Dependency failed",
            "failed_dependencies": ["step_1"]
        },
        "step_3": {
            "reason": "Dependency failed",
            "failed_dependencies": ["step_2"]
        }
    }

def test_execute_plan_partial_failure_with_independent_step():
    steps = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 0,
                "operation": "divide"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 5,
                "operation": "multiply"
            }
        },
        {
            "id": "step_3",
            "tool": "calculator",
            "arguments": {
                "a": 100,
                "b": 50,
                "operation": "add"
            }
        }
    ]

    result = execute_plan(steps)

    assert result["success"] is False

    assert result["failed_steps"] == {
        "step_1": "Cannot divide by zero"
    }

    assert "step_2" in result["skipped_steps"]

    assert "step_3" in result["results"]
    assert result["results"]["step_3"]["result"]["result"] == 150

def test_execute_steps_concurrently_runs_independent_steps():
    ready_steps = [
        {"id": "step_1", "tool": "calculator", "arguments": {}},
        {"id": "step_2", "tool": "calculator", "arguments": {}}
    ]

    execution_order = []

    def mock_execute_step(step, results, deadline):
        execution_order.append(step["id"])

        results[step["id"]] = {
            "arguments": step["arguments"],
            "result": {"success": True, "result": 100}
        }

        return {"success": True, "result": 100}

    with patch(
        "execution.scheduler.execute_step",
        side_effect=mock_execute_step
    ):
        completed = execute_steps_concurrently(
            ready_steps,
            results={},
            deadline=9999999999
        )

    assert len(execution_order) == 2
    assert set(execution_order) == {"step_1", "step_2"}

    assert completed["step_1"]["success"] is True
    assert completed["step_2"]["success"] is True