from graph import build_graph
from unittest.mock import patch
import json
from exceptions import TransientToolError
import pytest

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

USER_INPUT = "What is the weather in Bengaluru?"

VALID_PLAN = {
    "steps": [
        {
            "id": "step_1",
            "tool": "get_weather_by_city",
            "arguments": {"city": "Bengaluru"}
        }
    ],
    "unsupported": False
}

CLASSIFIED_INTENT = ["weather"]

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

EXPECTED_ANSWER = "The current temperature in Bengaluru is 25°C."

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
                    {
                        "message": {
                            "content": json.dumps(["weather"])
                        }
                    },
                    {
                        "message": {
                            "content": json.dumps(VALID_PLAN)
                        }
                    },
                    {
                        "message": {
                            "content": EXPECTED_ANSWER
                        }
                    }
                ]
                agent = build_graph()

                state = create_initial_state(USER_INPUT)

                result = agent.invoke(state)

                assert result["planning_error"] is False
                assert result["execution_error"] is False

                assert result["plan"] == VALID_PLAN

                assert result["execution_results"]["step_1"] == EXPECTED_WEATHER

                assert result["conversation_history"][-1] == {
                    "role": "assistant",
                    "content": EXPECTED_ANSWER
                }

                mock_llm.assert_called()
                assert mock_llm.call_count == 3

                mock_coordinates.assert_called_once_with(
                    "Bengaluru",
                    timeout=mock_coordinates.call_args.kwargs["timeout"]
                )

                mock_weather.assert_called_once_with(
                    12.9716,
                    77.5946,
                    timeout=mock_weather.call_args.kwargs["timeout"]
                )

INVALID_PLAN = {
    "steps": [],
    "unsupported": False
}

def test_agent_planning_failure():

    with patch("llm.call_llm") as mock_llm:
        with patch("tools.get_coordinates") as mock_coordinates:
            with patch("tools.get_weather") as mock_weather:

                mock_coordinates.return_value = {
                    "success": True,
                    "city": "Bengaluru",
                    "latitude": 12.9716,
                    "longitude": 77.5946
                }

                mock_llm.side_effect = [
                    {"message": {"content": json.dumps(["weather"])}},
                    {"message": {"content": json.dumps(INVALID_PLAN)}},
                    {"message": {"content": json.dumps(INVALID_PLAN)}},
                    {"message": {"content": json.dumps(INVALID_PLAN)}}
                ]
                agent = build_graph()

                state = create_initial_state(USER_INPUT)

                result = agent.invoke(state)

                assert result["planning_error"] is True
                assert result["execution_error"] is False

                assert result["plan"] == {
                        "steps": [],
                        "unsupported": True
                    }

                assert result["conversation_history"][-1] == {
                        "role": "assistant",
                        "content": "I couldn't generate a valid execution plan. Please try rephrasing your request."
                    }

                mock_llm.assert_called()
                assert mock_llm.call_count == 4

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

                mock_weather.side_effect = TransientToolError("Weather service unavailable")

                mock_llm.side_effect = [
                    {
                        "message": {
                            "content": json.dumps(["weather"])
                        }
                    },
                    {
                        "message": {
                            "content": json.dumps(VALID_PLAN)
                        }
                    }
                ]
                
                agent = build_graph()

                state = create_initial_state(USER_INPUT)

                result = agent.invoke(state)

                assert result["planning_error"] is False
                assert result["execution_error"] is True

                assert result["plan"] == VALID_PLAN

                assert result["conversation_history"][-1] == {
                        "role": "assistant",
                        "content": "Sorry, I couldn't complete your request. Please try again."
                    }

                mock_llm.assert_called()
                assert mock_llm.call_count == 2

                assert mock_coordinates.call_count == 3
                assert mock_weather.call_count == 3

def test_agent_final_response_failure():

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
                    {"message": {"content": json.dumps(["weather"])}},
                    {"message": {"content": json.dumps(VALID_PLAN)}},
                    RuntimeError("LLM response generation failed")
                ]

                agent = build_graph()

                state = create_initial_state(USER_INPUT)

                with pytest.raises(RuntimeError, match="LLM response generation failed"):
                    agent.invoke(state)

                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()
                assert mock_llm.call_count == 3

def test_agent_multiple_intents():

    user_input = "What's the weather in Bengaluru and convert 25 Celsius to Fahrenheit?"

    multi_intent_plan = {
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
        "unsupported": False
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
                    {
                        "message": {
                            "content": json.dumps([
                                "weather",
                                "temperature_conversion"
                            ])
                        }
                    },
                    {
                        "message": {
                            "content": json.dumps(multi_intent_plan)
                        }
                    },
                    {
                        "message": {
                            "content": "The weather in Bengaluru is 25°C. 25°C is 77°F."
                        }
                    }
                ]

                agent = build_graph()
                state = create_initial_state(user_input)

                result = agent.invoke(state)

                assert result["planning_error"] is False
                assert result["execution_error"] is False

                assert result["plan"] == multi_intent_plan
                
                assert result["execution_results"]["step_1"]["result"] == EXPECTED_WEATHER["result"]

                assert result["execution_results"]["step_2"]["result"]["value"] == 77.0

                assert mock_llm.call_count == 3
                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()

def test_agent_mixed_supported_and_unsupported():

    user_input = 'What\'s the weather in Mumbai and translate "Hello" into French?'

    weather_plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Mumbai"}
            }
        ],
        "unsupported": False
    }

    invalid_plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Mumbai"}
            },
            {
                "id": "step_2",
                "tool": "calculator",
                "arguments": {
                    "a": 2,
                    "b": 3,
                    "operation": "add"
                }
            }
        ],
        "unsupported": True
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
                    # Intent classification
                    {
                        "message": {
                            "content": json.dumps([
                                "weather",
                                "unsupported"
                            ])
                        }
                    },
                    # Initial invalid plan
                    {
                        "message": {
                            "content": json.dumps(invalid_plan)
                        }
                    },
                    # Corrected weather-only plan
                    {
                        "message": {
                            "content": json.dumps(weather_plan)
                        }
                    },
                    # Final response
                    {
                        "message": {
                            "content": (
                                "The weather in Mumbai is available. "
                                "Translation is currently unsupported."
                            )
                        }
                    }
                ]

                agent = build_graph()
                state = create_initial_state(user_input)

                result = agent.invoke(state)

                assert result["planning_error"] is False
                assert result["execution_error"] is False

                assert result["plan"] == weather_plan
                assert result["unsupported_operations"] == ["unsupported"]

                assert (
                    result["execution_results"]["step_1"]["result"]
                    == EXPECTED_WEATHER["result"]
                )

                assert mock_llm.call_count == 4
                mock_coordinates.assert_called_once()
                mock_weather.assert_called_once()
