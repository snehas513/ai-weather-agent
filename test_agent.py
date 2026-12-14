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

CLASSIFIED_INTENT = "weather"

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
                            "content": "weather"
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
                    {"message": {"content": "weather"}},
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
                            "content": "weather"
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
                    {"message": {"content": "weather"}},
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