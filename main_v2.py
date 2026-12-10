from llm import generate_execution_plan, generate_final_response
from execution import execute_plan

def main():
    conversation_history = []
    tool_result_history = []

    while True:
        user_input = input("You: ").strip()

        if not user_input:
            print("Empty input detected. Skipping.")
            continue

        if user_input.lower() == "exit":
            break

        conversation_history.append({
            "role": "user",
            "content": user_input
        })

        plan = generate_execution_plan(user_input, conversation_history[:-1], tool_result_history)

        if plan.get("unsupported", None):
            print("Agent: Sorry, I cannot handle that request yet.")
            continue

        results = execute_plan(plan["steps"])

        for step in plan["steps"]:
            tool_result_history.append({
                "user_request": user_input,
                "tool": step["tool"],
                "arguments": step["arguments"],
                "result": results[step["id"]]
            })

        answer = generate_final_response(
            user_input,
            plan,
            results
        )

        print("Agent:", answer)

        conversation_history.append({
            "role": "assistant",
            "content": answer
        })

if __name__ == "__main__":
    main()