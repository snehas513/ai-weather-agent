from unittest.mock import patch

from llm import generate_final_response, generate_fallback_response
from exceptions import TransientToolError

def test_generate_final_response_success():
    plan = {"steps": []}
    results = {"success": True, "results": {}}

    with patch("llm.call_llm", return_value={
        "choices": [
            {"message": {"content": "The result is 50."}}
        ]
    }):
        answer = generate_final_response(
            "Calculate 20 + 30",
            plan,
            results,
            []
        )

    assert answer == "The result is 50."

def test_generate_final_response_llm_failure():
    plan = {"steps": []}
    results = {
        "success": True,
        "results": {
            "step_1": {
                "arguments": {"a": 20, "b": 30, "operation": "add"},
                "result": {"success": True, "result": 50}
            }
        },
        "failed_steps": {},
        "skipped_steps": {}
    }

    with patch(
        "llm.call_llm",
        side_effect=TransientToolError("Groq rate limit exceeded")
    ):
        answer = generate_final_response(
            "Calculate 20 + 30",
            plan,
            results,
            []
        )

    assert answer == "step_1: 50"

def test_generate_fallback_response_partial_failure():
    results = {
        "success": False,
        "results": {
            "step_1": {
                "result": {"success": True, "result": 15}
            }
        },
        "failed_steps": {
            "step_2": {"reason": "Division by zero"}
        },
        "skipped_steps": {
            "step_3": {"reason": "Dependency failed"}
        }
    }

    answer = generate_fallback_response(results)

    assert "step_1: 15" in answer
    assert "step_2 failed: Division by zero" in answer
    assert "step_3 was skipped." in answer

def test_generate_final_response_llm_failure_with_unsupported_operations():
    plan = {"steps": []}
    results = {
        "success": True,
        "results": {
            "step_1": {
                "result": {"success": True, "result": 50}
            }
        },
        "failed_steps": {},
        "skipped_steps": {}
    }

    with patch(
        "llm.call_llm",
        side_effect=TransientToolError("Groq rate limit exceeded")
    ):
        answer = generate_final_response(
            "Calculate 20 + 30 and find its square root",
            plan,
            results,
            ["square root"]
        )
    print(answer)
    assert "step_1: 50" in answer
    assert "square root" in answer