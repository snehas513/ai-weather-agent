import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

from graph import build_graph

def main():
    agent = build_graph()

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

        state["conversation_history"].append({
            "role": "user",
            "content": user_input
        })

        state.update({
            "plan": {},
            "execution_results": {},
            "planning_error": False,
            "execution_error": False,
            "unsupported_operations": []
        })

        state = agent.invoke(state)

        answer = state["conversation_history"][-1]["content"]

        print("Agent:", answer)


if __name__ == "__main__":
    main()