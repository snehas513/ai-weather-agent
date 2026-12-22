
import pytest
from unittest.mock import patch
from copy import deepcopy

from planning import (
    validate_plan_structure,
    validate_plan_tools,
    validate_semantic_review,
    generate_validated_plan
)
from config import MAX_PLAN_CORRECTIONS
from exceptions import SemanticReviewError



# --------------------------------------------------
# Test data
# --------------------------------------------------

USER_INPUT = "What's the weather in Bengaluru?"
CONVERSATION_HISTORY = []
TOOL_RESULT_HISTORY = []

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

UNSUPPORTED_PLAN = {
    "operations": [
        {
            "description": "Tell me a joke",
            "supported": False
        }
    ],
    "steps": [],
    "unsupported": True,
    "unsupported_operations": ["Tell me a joke"]
}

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


# --------------------------------------------------
# validate_plan_structure() tests
# --------------------------------------------------

def test_validate_plan_structure_valid_supported_plan():
    assert validate_plan_structure(VALID_PLAN) is True


def test_validate_plan_structure_valid_unsupported_plan():
    assert validate_plan_structure(UNSUPPORTED_PLAN) is True


def test_validate_plan_structure_not_dictionary():
    with pytest.raises(ValueError, match="Plan must be a dictionary"):
        validate_plan_structure([])


def test_validate_plan_structure_missing_key():
    plan = deepcopy(VALID_PLAN)
    del plan["operations"]

    with pytest.raises(ValueError, match="Invalid plan keys"):
        validate_plan_structure(plan)


def test_validate_plan_structure_extra_key():
    plan = {**VALID_PLAN, "reason": "Not supported"}

    with pytest.raises(ValueError, match="Invalid plan keys"):
        validate_plan_structure(plan)


def test_validate_plan_structure_operations_not_list():
    plan = {**VALID_PLAN, "operations": {}}

    with pytest.raises(ValueError, match="Operations must be a list"):
        validate_plan_structure(plan)


def test_validate_plan_structure_operation_not_dictionary():
    plan = {**VALID_PLAN, "operations": ["weather"]}

    with pytest.raises(ValueError, match="Each operation must be a dictionary"):
        validate_plan_structure(plan)


def test_validate_plan_structure_invalid_operation_keys():
    plan = {
        **VALID_PLAN,
        "operations": [
            {
                "description": "Get weather",
                "supported": True,
                "reason": "Extra field"
            }
        ]
    }

    with pytest.raises(ValueError, match="Invalid operation keys"):
        validate_plan_structure(plan)


def test_validate_plan_structure_empty_operation_description():
    plan = {
        **VALID_PLAN,
        "operations": [
            {
                "description": " ",
                "supported": True
            }
        ]
    }

    with pytest.raises(ValueError, match="Operation description"):
        validate_plan_structure(plan)


def test_validate_plan_structure_supported_not_boolean():
    plan = {
        **VALID_PLAN,
        "operations": [
            {
                "description": "Get weather",
                "supported": "true"
            }
        ]
    }

    with pytest.raises(ValueError, match="Operation supported must be a boolean"):
        validate_plan_structure(plan)


def test_validate_plan_structure_steps_not_list():
    plan = {**VALID_PLAN, "steps": {}}

    with pytest.raises(ValueError, match="Plan steps must be a list"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_not_boolean():
    plan = {**VALID_PLAN, "unsupported": "false"}

    with pytest.raises(ValueError, match="Unsupported must be a boolean"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_operations_not_list():
    plan = {**VALID_PLAN, "unsupported_operations": "Translate"}

    with pytest.raises(ValueError, match="Unsupported operations must be a list"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_operations_not_strings():
    plan = {**VALID_PLAN, "unsupported_operations": [123]}

    with pytest.raises(ValueError, match="Unsupported operations must contain only strings"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_operations_mismatch():
    plan = deepcopy(VALID_PLAN)
    plan["unsupported_operations"] = ["Translate Hello"]

    with pytest.raises(ValueError, match="Unsupported operations do not match"):
        validate_plan_structure(plan)


def test_validate_plan_structure_unsupported_flag_mismatch():
    plan = {
        **UNSUPPORTED_PLAN,
        "unsupported": False
    }

    with pytest.raises(ValueError, match="Unsupported flag does not match"):
        validate_plan_structure(plan)


def test_validate_plan_structure_fully_unsupported_plan_with_steps():
    plan = {
        **UNSUPPORTED_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ]
    }

    with pytest.raises(ValueError, match="Fully unsupported plan cannot contain execution steps"):
        validate_plan_structure(plan)


def test_validate_plan_structure_supported_plan_without_steps():
    with pytest.raises(ValueError, match="Supported operations must have execution steps"):
        validate_plan_structure(INVALID_PLAN)

def test_validate_plan_structure_valid_dependencies():
    plan = deepcopy(VALID_PLAN)

    plan["operations"] = [
        {"description": "Calculate 100 + 2", "supported": True},
        {"description": "Get weather in Bengaluru", "supported": True},
        {"description": "Add 20 to calculation result", "supported": True}
    ]

    plan["steps"] = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": 100,
                "b": 2,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "get_weather_by_city",
            "arguments": {
                "city": "Bengaluru"
            }
        },
        {
            "id": "step_3",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_1"},
                "b": 20,
                "operation": "add"
            }
        }
    ]

    assert validate_plan_structure(plan) is True

def test_validate_plan_structure_missing_dependency():
    plan = deepcopy(VALID_PLAN)

    plan["steps"][0]["arguments"]["a"] = {
        "from_step": "step_99"
    }

    with pytest.raises(
        ValueError,
        match="Referenced step does not exist"
    ):
        validate_plan_structure(plan)

def test_validate_plan_structure_later_step_dependency():
    plan = deepcopy(VALID_PLAN)

    plan["steps"] = [
        {
            "id": "step_1",
            "tool": "calculator",
            "arguments": {
                "a": {"from_step": "step_2"},
                "b": 5,
                "operation": "add"
            }
        },
        {
            "id": "step_2",
            "tool": "calculator",
            "arguments": {
                "a": 10,
                "b": 20,
                "operation": "add"
            }
        }
    ]

    with pytest.raises(
        ValueError,
        match="Step dependency must reference an earlier step"
    ):
        validate_plan_structure(plan)

def test_validate_plan_structure_self_dependency():
    plan = deepcopy(VALID_PLAN)

    plan["steps"][0]["arguments"]["a"] = {
        "from_step": "step_1"
    }

    with pytest.raises(
        ValueError,
        match="Step dependency must reference an earlier step"
    ):
        validate_plan_structure(plan)

def test_validate_plan_structure_invalid_dependency_id():
    plan = deepcopy(VALID_PLAN)

    plan["steps"][0]["arguments"]["a"] = {
        "from_step": ""
    }

    with pytest.raises(ValueError, match="Invalid step dependency ID"):
        validate_plan_structure(plan)

# --------------------------------------------------
# validate_plan_tools() tests
# --------------------------------------------------

def test_validate_plan_tools_weather():
    assert validate_plan_tools(USER_INPUT, VALID_PLAN) == []


def test_validate_plan_tools_calculation():
    plan = {
        **VALID_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ]
    }

    assert validate_plan_tools("Calculate 10 + 5", plan) == []


def test_validate_plan_tools_temperature_conversion():
    plan = {
        **VALID_PLAN,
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
        ]
    }

    assert validate_plan_tools(
        "Convert 25 Celsius to Fahrenheit",
        plan
    ) == []


def test_validate_plan_tools_unsupported():
    assert validate_plan_tools(
        "Tell me a joke",
        UNSUPPORTED_PLAN
    ) == ["Tell me a joke"]


def test_validate_plan_tools_unknown_tool():
    plan = {
        **VALID_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "unknown_tool",
                "arguments": {}
            }
        ]
    }

    with pytest.raises(ValueError, match="is not available"):
        validate_plan_tools(USER_INPUT, plan)


def test_validate_plan_tools_weather_city_not_in_request():
    plan = {
        **VALID_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "get_weather_by_city",
                "arguments": {"city": "Mumbai"}
            }
        ]
    }

    with pytest.raises(ValueError, match="city was not mentioned"):
        validate_plan_tools(USER_INPUT, plan)


def test_validate_plan_tools_no_steps_and_not_unsupported():
    plan = {
        **VALID_PLAN,
        "steps": []
    }

    with pytest.raises(ValueError, match="Plan has no execution steps"):
        validate_plan_tools(USER_INPUT, plan)


def test_validate_plan_tools_unsupported_plan_with_steps():
    plan = {
        **UNSUPPORTED_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {"a": 10, "b": 5, "operation": "add"}
            }
        ]
    }

    with pytest.raises(ValueError, match="Plan with execution steps cannot be fully unsupported"):
        validate_plan_tools("Tell me a joke", plan)


def test_validate_plan_tools_mixed_supported_and_unsupported():
    plan = {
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
        "unsupported_operations": ["Translate Hello into French"]
    }

    assert validate_plan_tools(
        "What's the weather in Mumbai and translate Hello into French?",
        plan
    ) == ["Translate Hello into French"]


def test_validate_plan_tools_multiple_supported_operations():
    plan = {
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

    assert validate_plan_tools(
        "What's the weather in Bengaluru and convert 25 Celsius to Fahrenheit?",
        plan
    ) == []


# --------------------------------------------------
# generate_validated_plan() tests
# --------------------------------------------------

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_success(mock_review, mock_generate, mock_correct):
    mock_generate.return_value = VALID_PLAN

    mock_review.return_value = {
        "valid": True,
        "reason": "The plan correctly represents the request."
    }

    result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert result["plan"] == VALID_PLAN
    assert result["unsupported_operations"] == []

    mock_generate.assert_called_once_with(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )
    mock_correct.assert_not_called()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_corrects_invalid_structure(
    mock_review,
    mock_generate,
    mock_correct
):
    mock_generate.return_value = INVALID_PLAN
    mock_correct.return_value = VALID_PLAN
    mock_review.return_value = {
        "valid": True,
        "reason": "The plan correctly represents the request."
    }
    result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert result["plan"] == VALID_PLAN
    mock_correct.assert_called_once()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_second_correction_succeeds(
    mock_review,
    mock_generate,
    mock_correct
):
    mock_generate.return_value = INVALID_PLAN
    mock_correct.side_effect = [INVALID_PLAN, VALID_PLAN]
    mock_review.return_value = {
        "valid": True,
        "reason": "The plan correctly represents the request."
    }

    result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert result["plan"] == VALID_PLAN
    assert mock_correct.call_count == 2


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
def test_generate_validated_plan_all_attempts_fail(
    mock_generate,
    mock_correct
):
    mock_generate.return_value = INVALID_PLAN
    mock_correct.return_value = INVALID_PLAN

    with pytest.raises(
        ValueError,
        match="Supported operations must have execution steps"
    ):
        generate_validated_plan(
            USER_INPUT,
            CONVERSATION_HISTORY,
            TOOL_RESULT_HISTORY
        )

    assert mock_correct.call_count == MAX_PLAN_CORRECTIONS

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_unsupported_request(
    mock_review,
    mock_generate,
    mock_correct
):
    mock_generate.return_value = UNSUPPORTED_PLAN

    mock_review.return_value = {
        "valid": True,
        "reason": "The request is correctly classified as unsupported."
    }

    result = generate_validated_plan(
        "Tell me a joke",
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    print(result)
    assert result["plan"] == UNSUPPORTED_PLAN
    assert result["unsupported_operations"] == ["Tell me a joke"]

    mock_correct.assert_not_called()


@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_corrects_unknown_tool(
    mock_review,
    mock_generate,
    mock_correct
):
    invalid_tool_plan = {
        **VALID_PLAN,
        "steps": [
            {
                "id": "step_1",
                "tool": "unknown_tool",
                "arguments": {}
            }
        ]
    }

    mock_generate.return_value = invalid_tool_plan
    mock_correct.return_value = VALID_PLAN
    mock_review.return_value = {
        "valid": True,
        "reason": "The request is correctly classified as unsupported."
    }

    result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert result["plan"] == VALID_PLAN
    mock_correct.assert_called_once()

# --------------------------------------------------
# validate_plan_structure() tests
# --------------------------------------------------

def test_validate_plan_structure_invalid_step_arguments():
    plan = deepcopy(VALID_PLAN)
    plan["steps"][0]["arguments"] = "invalid"

    with  pytest.raises(ValueError, match="Step arguments must be a dictionary"):
        validate_plan_structure(plan)

def test_validate_plan_structure_duplicate_step_ids():
    plan = deepcopy(VALID_PLAN)

    second_step = deepcopy(plan["steps"][0])
    second_step["tool"] = "calculator"
    second_step["arguments"] = {
        "a": 10,
        "b": 20,
        "operation": "add"
    }

    plan["steps"].append(second_step)

    with pytest.raises(ValueError, match="Duplicate step ID"):
        validate_plan_structure(plan)

def test_validate_plan_structure_empty_step_id():
    plan = deepcopy(VALID_PLAN)
    plan["steps"][0]["id"] = ""

    with pytest.raises(ValueError, match="Step ID must be a non-empty string"):
        validate_plan_structure(plan)

def test_validate_plan_structure_missing_step_tool():
    plan = deepcopy(VALID_PLAN)
    del plan["steps"][0]["tool"]

    with pytest.raises(ValueError, match="Invalid step keys"):
        validate_plan_structure(plan)

def test_validate_plan_structure_invalid_step_tool_type():
    plan = deepcopy(VALID_PLAN)
    plan["steps"][0]["tool"] = 123

    with pytest.raises(ValueError, match="Step tool must be a non-empty string"):
        validate_plan_structure(plan)

def test_validate_plan_structure_invalid_step_id_type():
    plan = deepcopy(VALID_PLAN)
    plan["steps"][0]["id"] = 123

    with pytest.raises(ValueError, match="Step ID must be a non-empty string"):
        validate_plan_structure(plan)

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_corrects_semantic_mismatch(
    mock_review,
    mock_generate,
    mock_correct
):
    invalid_semantic_plan = deepcopy(VALID_PLAN)

    invalid_semantic_plan["operations"][0]["description"] = (
        "Get the weather in Mumbai"
    )

    mock_generate.return_value = invalid_semantic_plan
    mock_correct.return_value = VALID_PLAN

    mock_review.side_effect = [
        {
            "valid": False,
            "reason": "The operation description mentions Mumbai instead of Bengaluru."
        },
        {
            "valid": True,
            "reason": "The corrected plan represents the request."
        }
    ]

    result = generate_validated_plan(
        USER_INPUT,
        CONVERSATION_HISTORY,
        TOOL_RESULT_HISTORY
    )

    assert result["plan"] == VALID_PLAN

    assert mock_review.call_count == 2

    mock_correct.assert_called_once()

# --------------------------------------------------
# validate_semantic_review() tests
# --------------------------------------------------

def test_validate_semantic_review_valid():

    review = {
        "valid": True,
        "reason": "The plan correctly represents the request."
    }

    validate_semantic_review(review)


def test_validate_semantic_review_invalid_type():

    with pytest.raises(ValueError, match="JSON object"):
        validate_semantic_review(["invalid"])


def test_validate_semantic_review_missing_key():

    review = {"valid": True}

    with pytest.raises(ValueError, match="exactly"):
        validate_semantic_review(review)


def test_validate_semantic_review_extra_key():

    review = {
        "valid": True,
        "reason": "Looks correct.",
        "confidence": 0.9
    }

    with pytest.raises(ValueError, match="exactly"):
        validate_semantic_review(review)


def test_validate_semantic_review_invalid_valid_type():

    review = {
        "valid": "yes",
        "reason": "Looks correct."
    }

    with pytest.raises(ValueError, match="boolean"):
        validate_semantic_review(review)


def test_validate_semantic_review_empty_reason():

    review = {
        "valid": False,
        "reason": "  "
    }

    with pytest.raises(ValueError, match="non-empty string"):
        validate_semantic_review(review)

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_semantic_review_failure(
    mock_review,
    mock_generate,
    mock_correct
):
    mock_generate.return_value = VALID_PLAN

    mock_review.side_effect = SemanticReviewError(
        "Invalid semantic review response"
    )

    with pytest.raises(SemanticReviewError):
        generate_validated_plan(
            USER_INPUT,
            CONVERSATION_HISTORY,
            TOOL_RESULT_HISTORY
        )

    mock_correct.assert_not_called()

@patch("planning.correct_execution_plan")
@patch("planning.generate_execution_plan")
@patch("planning.review_execution_plan")
def test_generate_validated_plan_passes_history_to_semantic_reviewer(
    mock_review,
    mock_generate,
    mock_correct
):
    follow_up = "Add 10 to the previous result"

    previous_conversation = [
        {"role": "user", "content": "Calculate 10 + 5 * 2"},
        {"role": "assistant", "content": "The result is 20."}
    ]

    previous_tool_results = [
        {"step_id": "step_2", "result": 20}
    ]

    follow_up_plan = {
        "operations": [
            {
                "description": "Add 10 to the previous result",
                "supported": True
            }
        ],
        "steps": [
            {
                "id": "step_1",
                "tool": "calculator",
                "arguments": {
                    "a": 20,
                    "b": 10,
                    "operation": "add"
                }
            }
        ],
        "unsupported": False,
        "unsupported_operations": []
    }

    mock_generate.return_value = follow_up_plan
    mock_review.return_value = {
        "valid": True,
        "reason": "The historical result is correctly used."
    }

    result = generate_validated_plan(
        follow_up,
        previous_conversation,
        previous_tool_results
    )

    assert result["plan"] == follow_up_plan

    mock_review.assert_called_once_with(
        follow_up,
        follow_up_plan,
        previous_conversation,
        previous_tool_results
    )

    mock_correct.assert_not_called()