import json
import urllib.request
from urllib.error import HTTPError

from schemas import weather_tool, calculator_tool, temperature_tool
from execution import execute_plan

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"


def call_llm(payload):
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )

    with urllib.request.urlopen(request, timeout=180) as response:
        return json.loads(response.read())
    
def generate_execution_plan(user_input, conversation_history, tool_result_history):
    available_tools = [
        weather_tool,
        calculator_tool,
        temperature_tool
    ]
    
    prompt = f"""
    You are an execution planner. Your job is to convert the user's
    request into a valid JSON execution plan using the available tools.

    AVAILABLE TOOLS:
    {json.dumps(available_tools)}

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}

    CURRENT USER REQUEST:
    {user_input}

    EXECUTION PLAN RULES:

    1. Use only the available tools.
    2. Use exact tool names and argument names from their definitions.
    3. Each step must contain:
    - id
    - tool
    - arguments
    4. Use sequential step IDs: step_1, step_2, step_3, etc.
    5. If the request requires multiple dependent operations,
    create separate steps in execution order.
    6. Each step must reference only results from earlier steps
    in the CURRENT execution plan.

    DEPENDENCY RULES:

    There are three types of values:

    A. Values from tool-result history:
    - Prefer actual values from tool-result history when the user
    refers to a previous tool result.
    - Use the recorded result and its associated arguments.
    - Never use from_step to reference a result from a previous request.

    B. Values from conversation history:
    - Use conversation history to understand the user's intent and context.
    - Use it to identify which previous result the user is referring to.
    - Prefer structured tool-result history for exact tool outputs.
    - Do not use an older value when a newer relevant value exists,
    unless the user explicitly refers to the older value.

    C. Dependencies within the current execution plan:
    - Use this exact structure inside an argument:
    {{"from_step": "step_1"}}
    - Reference only an existing earlier step in the current plan.
    - Never reference future steps.
    - Never invent step IDs or references such as
    "previous_result" or "user_previous_request".

    CORRECT EXAMPLE 1 — Conversation history:

    Conversation history:
    User: What is 25 multiplied by 4?
    Assistant: The result is 100.

    Current request:
    Add 50 to that result.

    Correct output:
    {{
        "steps": [
            {{
                "id": "step_1",
                "tool": "calculator",
                "arguments": {{
                    "a": 100,
                    "b": 50,
                    "operation": "add"
                }}
            }}
        ],
        "unsupported": false
    }}

    CORRECT EXAMPLE 2 — Current plan dependency:

    Current request:
    Convert 100 Celsius to Fahrenheit, then add 50.

    Correct output:
    {{
        "steps": [
            {{
                "id": "step_1",
                "tool": "convert_temperature",
                "arguments": {{
                    "value": 100,
                    "from_unit": "celsius",
                    "to_unit": "fahrenheit"
                }}
            }},
            {{
                "id": "step_2",
                "tool": "calculator",
                "arguments": {{
                    "a": {{"from_step": "step_1"}},
                    "b": 50,
                    "operation": "add"
                }}
            }}
        ],
        "unsupported": false
    }}

    OUTPUT FORMAT:

    Always return a JSON object with exactly two top-level keys:
    - steps
    - unsupported

    If the request cannot be handled by the available tools,
    return:

    {{
        "steps": [],
        "unsupported": true
    }}

    Otherwise return:

    {{
        "steps": [...],
        "unsupported": false
    }}

    Never return a JSON array directly.
    Never include explanations or Markdown outside the JSON.
    Return only valid JSON.
    """

    print(f'conversation_history:  {conversation_history}')
    print(f'tool_result_history:  {tool_result_history}')
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "stream": False
    }

    response = call_llm(payload)

    # print("RAW LLM RESPONSE:", response["message"]["content"])

    return json.loads(response["message"]["content"])

def generate_final_response(user_input, plan, results):
    prompt = f"""
    User request:
    {user_input}

    Execution plan:
    {json.dumps(plan)}

    Execution results:
    {json.dumps(results)}

    Answer the user's request using the execution results.
    Do not invent or recalculate results.
    """

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are a helpful assistant. Give clear and concise answers."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False
    }

    response = call_llm(payload)

    return response["message"]["content"]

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
    print(plan)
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