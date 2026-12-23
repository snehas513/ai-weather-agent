import logging

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

from graph import build_graph
from database.repository import (
    create_conversation, 
    save_message, 
    get_conversation_messages,
    save_tool_result,
    get_latest_conversation_id,
    get_conversation_tool_results
)

def main():
    agent = build_graph()

    conversation_id = get_latest_conversation_id()
    logger = logging.getLogger(__name__)
    logger.debug(conversation_id)
    if conversation_id is None:
        conversation_id = create_conversation()

    state = {
        "conversation_history": [],
        "tool_result_history": [],
        "plan": {},
        "execution_results": {},
        "planning_error": False,
        "execution_error": False,
        "unsupported_operations": []
    }

    while True:
        user_input = input("You: ").strip()

        if not user_input:
            continue

        if user_input.lower() == "exit":
            break

        message_id = save_message(
            conversation_id,
            "user",
            user_input
        )

        state["conversation_history"] = get_conversation_messages(
            conversation_id,
            limit=6
        )

        state["tool_result_history"] = get_conversation_tool_results(
            conversation_id,
            limit=6
        )

        state.update({
            "plan": {},
            "execution_results": {},
            "planning_error": False,
            "execution_error": False,
            "unsupported_operations": []
        })

        state = agent.invoke(state)

        execution = state["execution_results"]

        if execution.get("success"):
            for step in state["plan"]["steps"]:
                step_result = execution["results"][step["id"]]

                save_tool_result(
                    conversation_id=conversation_id,
                    message_id=message_id,
                    tool=step["tool"],
                    arguments=step_result["arguments"],
                    result=step_result["result"],
                    status="success"
                )

        answer = state["conversation_history"][-1]["content"]

        print("Agent:", answer)

        save_message(
            conversation_id,
            "assistant",
            answer
        )


if __name__ == "__main__":
    main()