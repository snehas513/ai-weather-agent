import json
import urllib.request
from schemas import weather_tool, calculator_tool, temperature_tool
from urllib.error import HTTPError, URLError
from exceptions import TransientToolError, PermanentToolError

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"

def call_llm(payload):
    request = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read())

    except HTTPError as error:
        if error.code in (408, 429) or 500 <= error.code < 600:
            raise TransientToolError(str(error)) from error
        raise PermanentToolError(str(error)) from error

    except (TimeoutError, URLError) as error:
        raise TransientToolError(str(error)) from error

    except json.JSONDecodeError as error:
        raise TransientToolError(str(error)) from error
        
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

    0. FIRST determine whether the current user request requires
    one or more available tools.

    If the request does not require any available tool,
    return an empty steps array and unsupported=true.

    Never invent a calculation or tool operation to fill the plan.

    Before generating a calculator step, verify that the requested
    arithmetic operation is supported by the calculator tool.

    Supported operations are: add, subtract, multiply, divide.

    Never substitute an unsupported operation with a different
    supported operation.

    If the requested operation is unsupported, return:
    {{"steps": [], "unsupported": true}}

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
    - Use the recorded result value, not its original input arguments,
    when the user refers to a previous result.
    - Extract new operands and operations from the current user request.
    - Do not reuse previous input arguments unless the user explicitly
    refers to those arguments.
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

    IMPORTANT:
    Examples are provided only to demonstrate the expected JSON structure
    and reasoning pattern.

    Never copy tools, numbers, operations, or steps from an example
    into the current execution plan unless they are explicitly required
    by the current user request.

    Generate the plan using only the current request and relevant
    conversation history.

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

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Return only valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "stream": False
    }

    response = call_llm(payload)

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

def correct_execution_plan(user_input, intent, invalid_plan, validation_error):
    available_tools = [
        weather_tool,
        calculator_tool,
        temperature_tool
    ]
        
    prompt = f"""
    You are an execution-plan correction engine. Your job is to convert the user's
    request into a valid JSON execution plan using the available tools.

    AVAILABLE TOOLS:
    {json.dumps(available_tools)}

    CURRENT USER REQUEST:
    {user_input}

    CLASSIFIED INTENT:
    {intent}

    INVALID PLAN:
    {json.dumps(invalid_plan)}

    VALIDATION ERROR:
    {str(validation_error)}

    Correct the invalid execution plan using the validation error.

    IMPORTANT RULES:
    - The classified intent is authoritative. Do not change it.
    - Generate a plan that matches the classified intent.
    - For weather, use only get_weather_by_city.
    - For calculation, use only calculator.
    - For temperature_conversion, use only convert_temperature.
    - For unsupported, return an empty steps list and unsupported=true.
    - Preserve the original user's intent.
    - Use only available tools and their defined arguments.
    - Do not introduce unrelated operations.

    STEP STRUCTURE:
    - Every step must contain exactly these three keys:
    id, tool, arguments.
    - Never use alternative keys such as function or parameters.
    - The id must follow the format step_1, step_2, etc.
    - The tool must be an exact available tool name.
    - arguments must contain the arguments defined for that tool.

    Return a JSON object with exactly two keys:
    - steps
    - unsupported

    If the classified intent is unsupported, return:
    {{
        "steps": [],
        "unsupported": true
    }}

    Return only valid JSON. Do not include explanations or Markdown.
    """

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are an execution-plan correction engine. Return only valid JSON."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False
    }

    response = call_llm(payload)

    return json.loads(response["message"]["content"])

def classify_intent(user_input, conversation_history, tool_result_history):
        
    prompt = f"""
    You are an intent classification engine.

    Classify the CURRENT USER REQUEST into exactly one of these categories:

    1. weather
    The user wants to retrieve weather information for a city or location.

    2. calculation
    The user wants to perform a mathematical calculation.
    This includes follow-up calculations that depend on previous results.

    3. temperature_conversion
    The user wants to convert a temperature from one unit to another.
    This includes follow-up conversions that depend on previous results.

    4. unsupported
    The request does not match any of the available capabilities.

    IMPORTANT RULES:
    - Classify the current request, not previous requests.
    - Use conversation history to understand references such as "that result",
    "add 50 to it", or "convert that to Fahrenheit".
    - Use tool result history when a follow-up refers to a previous tool result.
    - Do not classify a request based only on unrelated previous requests.
    - Do not assume an unsupported request is supported just because a
    previous request used an available tool.

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}

    CURRENT USER REQUEST:
    {user_input}

    Return exactly one category name:
    weather, calculation, temperature_conversion, or unsupported.
    """

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are an intent classification engine. Return exactly one category name."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False
    }

    response = call_llm(payload)

    return response["message"]["content"].strip()
