
import pytest
from unittest.mock import patch

from planning import (
    validate_plan_structure,
    validate_plan_intent,
    generate_validated_plan
)


# --------------------------------------------------
# validate_plan_structure() tests
# --------------------------------------------------

def test_validate_plan_structure_valid_supported_plan():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Bengaluru"}
            }
        ],
        "unsupported": False
    }

    assert validate_plan_structure(plan) is True


def test_validate_plan_structure_valid_unsupported_plan():
    plan = {
        "steps": [],
        "unsupported": True
    }

    assert validate_plan_structure(plan) is True


def test_validate_plan_structure_not_dictionary():
    with pytest.raises(ValueError, match="Plan must be a dictionary"):
        validate_plan_structure([])


def test_validate_plan_structure_missing_key():
    plan = {
        "steps": []
    }

    with pytest.raises(ValueError, match="Invalid plan keys"):
        validate_plan_structure(plan)


def test_validate_plan_structure_extra_key():
    plan = {
        "steps": [],
        "unsupported": True,
        "reason": "Not supported"
    }

    with pytest.raises(ValueError, match="Invalid plan keys"):
        validate_plan_structure(plan)


def test_validate_plan_structure_steps_not_list():
    plan = {
        "steps": {},
        "unsupported": False
    }

    with pytest.raises(ValueError, match="Plan steps must be a list"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_not_boolean():
    plan = {
        "steps": [],
        "unsupported": "false"
    }

    with pytest.raises(ValueError, match="Unsupported must be a boolean"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_plan_with_steps():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": True
    }

    with pytest.raises(ValueError, match="Unsupported plan cannot contain execution steps"):
        validate_plan_structure(plan)


def test_validate_plan_structure_supported_plan_without_steps():
    plan = {
        "steps": [],
        "unsupported": False
    }

    with pytest.raises(ValueError, match="Supported plan must contain execution steps"):
        validate_plan_structure(plan)


# --------------------------------------------------
# validate_plan_intent() tests
# --------------------------------------------------

def test_validate_plan_intent_weather():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Bengaluru"}
            }
        ],
        "unsupported": False
    }

    assert validate_plan_intent("What's the weather in Bengaluru?", ["weather"], plan) == []


def test_validate_plan_intent_calculation():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": False
    }

    assert validate_plan_intent("Calculate 10 + 5", ["calculation"], plan) == []


def test_validate_plan_intent_temperature_conversion():
    plan = {
        "steps": [
            {
                "id": "step_1",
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

    assert validate_plan_intent("Convert 25 Celsius to Fahrenheit", ["temperature_conversion"], plan) == []


def test_validate_plan_intent_unsupported():
    plan = {
        "steps": [],
        "unsupported": True
    }

    assert validate_plan_intent("Tell me a joke", ["unsupported"], plan) == ['unsupported']


def test_validate_plan_intent_unsupported_with_steps():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": True
    }

    with pytest.raises(ValueError, match="Unsupported intent cannot have execution steps"):
        validate_plan_intent("Tell me a joke", ["unsupported"], plan)


def test_validate_plan_intent_supported_but_unsupported_plan():
    plan = {
        "steps": [],
        "unsupported": True
    }

    with pytest.raises(ValueError, match="Supported intent cannot have an unsupported plan"):
        validate_plan_intent("What's the weather in Bengaluru?", ["weather"], plan)


def test_validate_plan_intent_wrong_tool():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": False
    }

    with pytest.raises(ValueError, match="not allowed for intent"):
        validate_plan_intent("What's the weather in Bengaluru?", ["weather"], plan)


def test_validate_plan_intent_unknown_intent():
    plan = {
        "steps": [],
        "unsupported": True
    }

    assert validate_plan_intent("", ["unknown"], plan) == ['unsupported']


def test_validate_plan_intent_multiple_steps_one_wrong_tool():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Bengaluru"}
            },
            {
                "id": "step_2",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": False
    }

    with pytest.raises(ValueError, match="not allowed for intent"):
        validate_plan_intent("What's the weather in Bengaluru?", ["weather"], plan)


# --------------------------------------------------
# generate_validated_plan() integration tests
# --------------------------------------------------

USER_INPUT = "What is the weather in Bengaluru?"
CONVERSATION_HISTORY = []
TOOL_RESULT_HISTORY = []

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

UNSUPPORTED_PLAN = {
    "steps": [],
    "unsupported": True
}


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_success(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather"]
    mock_generate.return_value = VALID_PLAN

    planning_result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )
    plan = planning_result["plan"]
    
    assert plan == VALID_PLAN
    mock_classify.assert_called_once()
    mock_generate.assert_called_once()
    mock_correct.assert_not_called()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_corrects_invalid_structure(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather"]

    invalid_plan = {
        "steps": [],
        "unsupported": False
    }

    mock_generate.return_value = invalid_plan
    mock_correct.return_value = VALID_PLAN

    planning_result = generate_validated_plan(
            USER_INPUT,
            CONVERSATION_HISTORY,
            TOOL_RESULT_HISTORY
        )
    plan = planning_result["plan"]

    assert plan == VALID_PLAN
    mock_correct.assert_called_once()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_corrects_invalid_intent(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather"]

    invalid_plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ],
        "unsupported": False
    }

    mock_generate.return_value = invalid_plan
    mock_correct.return_value = VALID_PLAN

    planning_result = generate_validated_plan(
                USER_INPUT,
                CONVERSATION_HISTORY,
                TOOL_RESULT_HISTORY
            )
    plan = planning_result["plan"]
    
    assert plan == VALID_PLAN
    mock_correct.assert_called_once()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_second_correction_succeeds(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather"]

    invalid_plan = {
        "steps": [],
        "unsupported": False
    }

    mock_generate.return_value = invalid_plan
    mock_correct.side_effect = [invalid_plan, VALID_PLAN]

    planning_result = generate_validated_plan(
                    USER_INPUT,
                    CONVERSATION_HISTORY,
                    TOOL_RESULT_HISTORY
                )
    plan = planning_result["plan"]
    
    assert plan == VALID_PLAN
    assert mock_correct.call_count == 2


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_all_attempts_fail(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather"]

    invalid_plan = {
        "steps": [],
        "unsupported": False
    }

    mock_generate.return_value = invalid_plan
    mock_correct.return_value = invalid_plan

    with pytest.raises(ValueError, match="Supported plan must contain execution steps"):
        generate_validated_plan(
            USER_INPUT,
            CONVERSATION_HISTORY,
            TOOL_RESULT_HISTORY
        )

    assert mock_correct.call_count == 2


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_unsupported_request(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["unsupported"]
    mock_generate.return_value = UNSUPPORTED_PLAN

    planning_result = generate_validated_plan(
                    USER_INPUT,
                    CONVERSATION_HISTORY,
                    TOOL_RESULT_HISTORY
                )
    plan = planning_result["plan"]    

    assert plan == UNSUPPORTED_PLAN
    mock_correct.assert_not_called()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_wrong_classified_intent(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["calculation"]
    mock_generate.return_value = VALID_PLAN
    mock_correct.return_value = VALID_PLAN

    with pytest.raises(ValueError, match="not allowed for intent"):
        generate_validated_plan(
            USER_INPUT,
            CONVERSATION_HISTORY,
            TOOL_RESULT_HISTORY
        )

    assert mock_correct.call_count == 2
    mock_classify.assert_called_once()

def test_validate_plan_intent_mixed_supported_and_unsupported():
    plan = {
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Mumbai"}
            }
        ],
        "unsupported": False
    }

    assert validate_plan_intent(
        "What's the weather in Mumbai and translate Hello into French?",
        ["weather", "unsupported"],
        plan
    ) == ["unsupported"]

def test_validate_plan_intent_multiple_supported():
    plan = {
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

    assert validate_plan_intent(
        "What's the weather in Bengaluru and convert 25 Celsius to Fahrenheit?",
        ["weather", "temperature_conversion"],
        plan
    ) == []

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.classify_intent")
def test_generate_validated_plan_mixed_intents(
    mock_classify,
    mock_generate,
    mock_correct
):
    mock_classify.return_value = ["weather", "unsupported"]

    mock_generate.return_value = VALID_PLAN

    planning_result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert planning_result["plan"] == VALID_PLAN
    assert planning_result["unsupported_operations"] == ["unsupported"]

    mock_correct.assert_not_called()