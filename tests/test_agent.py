
import json
from unittest.mock import patch

import pytest

from graph import build_graph
from exceptions import TransientToolError, SemanticReviewError
from execution.step_executor import execute_step

def create_initial_state(user_input):
    return {
        "conversation_history": [
            {
                "role": "user",
                "content": user_input
            }
        ],
        "tool_result_history": [],
        "plan": {},
        "execution_results": {},
        "planning_error": False,
        "execution_error": False
    }


def groq_response(content):
    """Create a mock response using Groq's OpenAI-compatible format."""
    return {
        "choices": [
            {
                "message": {
                    "content": content
                }
            }
        ]
    }


USER_INPUT = "What is the weather in Bengaluru?"

VALID_PLAN = {
    "operations": [
        {
            "description": "Get the weather in Bengaluru",
            "supported": True
        }
    ],
    "steps": [
        {
            "id": "step_1",
            "tool": "get_weather_by_city",
            "arguments": {"city": "Bengaluru"}
        }
    ],
    "unsupported": False,
    "unsupported_operations": []
}


EXPECTED_WEATHER = {
    "success": True,
    "result": {
        "time": "2026-12-14T12:00",
        "temperature": {"value": 25, "unit": "°C"},
        "humidity": {"value": 60, "unit": "%"},
        "wind_speed": {"value": 10, "unit": "km/h"},
        "city": "Bengaluru"
    }
}


def test_agent_successful_weather_query():

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_coordinates.return_value = {
                    "success": True,
                    "city": "Bengaluru",
                    "latitude": 12.9716,
                    "longitude": 77.5946
                }

                mock_weather.return_value = {
                    "success": True,
                    "result": {
                        "time": "2026-12-14T12:00",
                        "temperature": {"value": 25, "unit": "°C"},
                        "humidity": {"value": 60, "unit": "%"},
                        "wind_speed": {"value": 10, "unit": "km/h"}
                    }
                }

                mock_llm.side_effect = [
                    groq_response(json.dumps(VALID_PLAN)),
                    groq_response(json.dumps({
                        "valid": True,
                        "reason": "The plan correctly represents the request."
                    })),
                    groq_response(
                        "The weather in Bengaluru is 25°C, "
                        "with 60% humidity and wind speed of 10 km/h."
                    )
                ]

                agent = build_graph()
                result = agent.invoke(create_initial_state(USER_INPUT))

                assert result["planning_error"] is False
                assert result["execution_error"] is False
                assert result["plan"] == VALID_PLAN

                assert (
                    result["execution_results"]["results"]
                    ["step_1"]["result"]["result"]
                    == EXPECTED_WEATHER["result"]
                )

                assert result["conversation_history"][-1]["role"] == "assistant"
                assert "25°C" in result["conversation_history"][-1]["content"]

                assert mock_llm.call_count == 3

                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()


INVALID_PLAN = {
    "operations": [
        {
            "description": "Get the weather in Bengaluru",
            "supported": True
        }
    ],
    "steps": [],
    "unsupported": False,
    "unsupported_operations": []
}


def test_agent_planning_failure():

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_llm.return_value = groq_response(
                    json.dumps(INVALID_PLAN)
                )

                agent = build_graph()
                result = agent.invoke(create_initial_state(USER_INPUT))

                assert result["planning_error"] is True
                assert result["execution_error"] is False

                assert result["conversation_history"][-1]["role"] == "assistant"
                assert (
                    "couldn't generate a valid execution plan"
                    in result["conversation_history"][-1]["content"].lower()
                )

                assert mock_llm.call_count == 1 + 2  # Initial plan + corrections

                mock_coordinates.assert_not_called()
                mock_weather.assert_not_called()


def test_agent_execution_failure():

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_coordinates.return_value = {
                    "success": True,
                    "city": "Bengaluru",
                    "latitude": 12.9716,
                    "longitude": 77.5946
                }

                mock_weather.side_effect = TransientToolError(
                    "Weather service unavailable"
                )

                mock_llm.side_effect = [
                    groq_response(json.dumps(VALID_PLAN)),
                    groq_response(json.dumps({
                        "valid": True,
                        "reason": "The plan correctly represents the request."
                    })),
                    groq_response(
                        "Sorry, I couldn't complete your request. Please try again."
                    )
                ]

                agent = build_graph()
                result = agent.invoke(create_initial_state(USER_INPUT))

                assert result["planning_error"] is False
                assert result["execution_error"] is True
                assert result["plan"] == VALID_PLAN

                assert result["conversation_history"][-1]["role"] == "assistant"
                assert (
                    "couldn't complete your request"
                    in result["conversation_history"][-1]["content"].lower()
                )

                assert mock_llm.call_count == 3
                assert mock_coordinates.call_count == 3
                assert mock_weather.call_count == 3


def test_agent_final_response_failure():

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:
                with patch(
                    "execution.scheduler.execute_step",
                    wraps=execute_step
                ) as mock_execute:

                    mock_coordinates.return_value = {
                        "success": True,
                        "city": "Bengaluru",
                        "latitude": 12.9716,
                        "longitude": 77.5946
                    }

                    mock_weather.return_value = {
                        "success": True,
                        "result": EXPECTED_WEATHER["result"]
                    }

                    mock_llm.side_effect = [
                        groq_response(json.dumps(VALID_PLAN)),
                        groq_response(json.dumps({
                            "valid": True,
                            "reason": "The plan correctly represents the request."
                        })),
                        RuntimeError("LLM response generation failed")
                    ]

                    agent = build_graph()

                    with pytest.raises(
                        RuntimeError,
                        match="LLM response generation failed"
                    ):
                        agent.invoke(create_initial_state(USER_INPUT))

                    assert mock_llm.call_count == 3
                    assert mock_execute.call_count == 1
                    assert mock_coordinates.call_count == 1
                    assert mock_weather.call_count == 1


def test_agent_multiple_intents():

    user_input = (
        "What's the weather in Bengaluru and "
        "convert 25 Celsius to Fahrenheit?"
    )

    multi_intent_plan = {
        "operations": [
            {
                "description": "Get the weather in Bengaluru",
                "supported": True
            },
            {
                "description": "Convert 25 Celsius to Fahrenheit",
                "supported": True
            }
        ],
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Bengaluru"}
            },
            {
                "id": "step_2",
                "tool": "convert_temperature",
                "arguments": {
                    "value": 25,
                    "from_unit": "celsius",
                    "to_unit": "fahrenheit"
                }
            }
        ],
        "unsupported": False,
        "unsupported_operations": []
    }

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_coordinates.return_value = {
                    "success": True,
                    "city": "Bengaluru",
                    "latitude": 12.9716,
                    "longitude": 77.5946
                }

                mock_weather.return_value = {
                    "success": True,
                    "result": EXPECTED_WEATHER["result"]
                }

                mock_llm.side_effect = [
                    groq_response(json.dumps(multi_intent_plan)),
                    groq_response(json.dumps({
                        "valid": True,
                        "reason": "The plan correctly represents the request."
                    })),
                    groq_response(
                        "The weather in Bengaluru is 25°C. "
                        "25°C is equivalent to 77°F."
                    )
                ]

                agent = build_graph()
                result = agent.invoke(create_initial_state(user_input))

                assert result["planning_error"] is False
                assert result["execution_error"] is False
                assert result["plan"] == multi_intent_plan

                assert (
                    result["execution_results"]["results"]
                    ["step_1"]["result"]["result"]
                    == EXPECTED_WEATHER["result"]
                )

                assert (
                    result["execution_results"]["results"]
                    ["step_2"]["result"]["result"]["value"]
                    == 77.0
                )

                assert mock_llm.call_count == 3
                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()


def test_agent_mixed_supported_and_unsupported():

    user_input = (
        "What's the weather in Mumbai and "
        'translate "Hello" into French?'
    )

    weather_plan = {
        "operations": [
            {
                "description": "Get the weather in Mumbai",
                "supported": True
            },
            {
                "description": "Translate Hello into French",
                "supported": False
            }
        ],
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Mumbai"}
            }
        ],
        "unsupported": False,
        "unsupported_operations": [
            "Translate Hello into French"
        ]
    }

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_coordinates.return_value = {
                    "success": True,
                    "city": "Mumbai",
                    "latitude": 19.0760,
                    "longitude": 72.8777
                }

                mock_weather.return_value = {
                    "success": True,
                    "result": EXPECTED_WEATHER["result"]
                }

                mock_llm.side_effect = [
                    groq_response(json.dumps(weather_plan)),
                    groq_response(json.dumps({
                        "valid": True,
                        "reason": "The plan correctly represents the request."
                    })),
                    groq_response(
                        "The weather information for Mumbai is available."
                    )
                ]

                agent = build_graph()
                result = agent.invoke(create_initial_state(user_input))

                assert result["planning_error"] is False
                assert result["execution_error"] is False

                assert result["plan"] == weather_plan

                assert result["unsupported_operations"] == [
                    "Translate Hello into French"
                ]

                assert (
                    result["execution_results"]["results"]
                    ["step_1"]["result"]["result"]
                    == EXPECTED_WEATHER["result"]
                )

                response = result["conversation_history"][-1]["content"]

                assert "Mumbai" in response
                assert "Translate Hello into French" in response

                assert mock_llm.call_count == 3
                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()