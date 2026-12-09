import json
import urllib.request
from urllib.error import HTTPError

from tools import get_weather_by_city, calculator, convert_temperature
from schemas import weather_tool, calculator_tool, temperature_tool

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

SYSTEM_PROMPT = """
You are a helpful AI assistant with access to multiple tools.

Your responsibilities:

1. Understand the user's intent.
2. Use the appropriate tool when needed.
3. Use conversation history to understand follow-up questions.
4. Preserve relevant context across different tools and topics.
5. Never invent tool results or claim a tool was executed when it wasn't.
6. If required information is missing, ask the user for clarification.
7. Respond accurately and concisely.

Available tools:
- get_weather_by_city: Retrieves current weather for a city.
- calculator: Performs basic arithmetic calculations.
- convert_temperature: Converts temperatures between Celsius and Fahrenheit.

Guidelines:
- Use the calculator for mathematical operations.
- Use the weather tool for current weather queries.
- Use the temperature converter for Celsius and Fahrenheit conversions.
- Select the appropriate tool based on the user's intent.
- Do not use weather information to answer unrelated questions.
- Do not assume every user message refers to the immediately preceding topic.
- Resolve references such as "that result" using relevant conversation history.
- When a user asks to calculate using a previous result, use the actual numeric result from history.
- Never substitute an unrelated value for a previous calculation result.
- Do not describe a calculation result as a weather measurement.
- The weather tool provides current weather only, not forecasts.
- Do not invent information.

Response style:
- Be direct and concise.
- Avoid unnecessary greetings, enthusiasm, and follow-up questions.
- Do not repeat information unless necessary.
- Answer only what the user asked.
"""

messages = [
    {
        "role": "system",
        "content": SYSTEM_PROMPT
    }
]

while True:
    user_input = input("You: ")

    if user_input.lower() == "exit":
        break

    messages.append({
        "role": "user",
        "content": user_input
    })

    payload = {
        "model": MODEL,
        "messages": messages,
        "tools": [weather_tool, calculator_tool, temperature_tool],
        "stream": False
    }


    try:
        llm_response = call_llm(payload)

        print("TOOL CALLS llm_response:", json.dumps(llm_response, indent=2))

        tool_calls = llm_response["message"].get("tool_calls", [])

        print("TOOL CALLS:", json.dumps(tool_calls, indent=2))

        if tool_calls:
            for tool_call in tool_calls:
                function_name = tool_call["function"]["name"]
                arguments = tool_call["function"]["arguments"]

                if function_name == "get_weather_by_city":
                    result = get_weather_by_city(**arguments)

                elif function_name == "calculator":
                    result = calculator(**arguments)

                elif function_name == "convert_temperature":
                    result = convert_temperature(**arguments)

                else:
                    result = {"success": False, "error": "Unknown tool"}

                messages.append(llm_response["message"])

                messages.append({
                    "role": "tool",
                    "tool_name": function_name,
                    "content": json.dumps(result)
                })

            payload["messages"] = messages

            final_response = call_llm(payload)

            print(f'Agent: {final_response["message"]["content"]}')
        else:
            # No tool requested; print Qwen's response directly
            print(f'Agent: {llm_response["message"]["content"]}')

    except HTTPError as e:
        print("Status:", e.code)
        print("Error:", e.read().decode())

    except (ValueError, KeyError, TypeError) as e:
        print("Processing error:", e)

