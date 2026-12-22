from database.repository import (
    create_conversation, save_message,
    save_tool_result,
    get_conversation_messages,
    get_conversation_tool_results
)



def test_create_conversation():
    conversation_id = create_conversation()

    assert conversation_id is not None
    assert len(conversation_id) == 36


def test_save_message():
    conversation_id = create_conversation()

    message_id = save_message(
        conversation_id,
        "user",
        "What is the weather in Bangalore?"
    )

    assert message_id is not None

from database.repository import save_tool_result


def test_save_tool_result():
    conversation_id = create_conversation()

    message_id = save_message(
        conversation_id,
        "user",
        "What is the weather in Bangalore?"
    )

    tool_result_id = save_tool_result(
        conversation_id=conversation_id,
        message_id=message_id,
        tool="get_weather_by_city",
        arguments={"city": "Bangalore"},
        result={"temperature": 28.5, "unit": "C"},
        status="success"
    )

    assert tool_result_id is not None


def test_get_conversation_messages():
    conversation_id = create_conversation()

    save_message(conversation_id, "user", "Calculate 100 + 50")
    save_message(conversation_id, "assistant", "The result is 150.")

    messages = get_conversation_messages(conversation_id)

    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "Calculate 100 + 50"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["content"] == "The result is 150."


def test_get_conversation_tool_results():
    conversation_id = create_conversation()

    message_id = save_message(
        conversation_id,
        "user",
        "Calculate 100 + 50"
    )

    save_tool_result(
        conversation_id=conversation_id,
        message_id=message_id,
        tool="calculator",
        arguments={"a": 100, "b": 50, "operation": "add"},
        result={"success": True, "result": 150},
        status="success"
    )

    results = get_conversation_tool_results(conversation_id)

    assert len(results) == 1
    assert results[0]["tool"] == "calculator"
    assert results[0]["result"]["result"] == 150
    assert results[0] == {
        "user_request": "Calculate 100 + 50",
        "tool": "calculator",
        "arguments": {
            "a": 100,
            "b": 50,
            "operation": "add"
        },
        "result": {
            "success": True,
            "result": 150
        }
    }