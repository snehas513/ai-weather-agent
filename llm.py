import json
import urllib.request
from urllib.error import HTTPError, URLError

from exceptions import TransientToolError, PermanentToolError
from schemas import weather_tool, calculator_tool, temperature_tool

OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL = "qwen2.5:3b"

AVAILABLE_TOOLS = [
    weather_tool,
    calculator_tool,
    temperature_tool
]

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
    
    prompt = f"""
    You are an execution planner. Your job is to convert the user's
    request into a valid JSON execution plan using the available tools.

    AVAILABLE TOOLS:
    {json.dumps(AVAILABLE_TOOLS)}

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}

    CURRENT USER REQUEST:
    {user_input}

    EXECUTION PLAN RULES:

    0. FIRST determine whether the current user request requires
    one or more available tools.

    A request may contain multiple independent or dependent tasks
    that require different available tools.

    Identify every supported task in the current request and create
    execution steps for all of them.

    For example:
    - "What's the weather in Bangalore and convert 25 Celsius to Fahrenheit?"
    requires weather and temperature conversion.
    - "Calculate 20 + 30 and tell me the weather in Delhi"
    requires calculation and weather.

    Do not stop after identifying the first supported task.

    If none of the requested tasks can be handled by the available tools,
    return an empty steps array and unsupported=true.

    Never invent a calculation or tool operation to fill the plan.

    If an individual requested operation is unsupported,
    do not create a step for that operation.
    Continue creating steps for all supported operations.
    Only return an empty steps array and unsupported=true
    when none of the requested operations are supported.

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
    7. A plan may contain steps using different available tools.
    Include all supported tasks from the current request.
    Do not omit a supported task just because another task
    in the same request is unsupported.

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

def generate_final_response(user_input, plan, results, unsupported_operations):
    prompt = f"""
    User request:
    {user_input}

    Execution plan:
    {json.dumps(plan)}

    Execution results:
    {json.dumps(results)}

    Unsupported operations:
    {json.dumps(unsupported_operations)}

    Answer the user's request using only the execution results.

    Rules:
    1. Report results only for operations present in the execution plan.
    2. Do not answer or attempt operations that are absent from the execution plan.
    3. Explicitly state that the operations listed under Unsupported operations could not be handled.
    4. Never claim an operation was executed unless its result is present in the execution results.
    5. Do not invent or recalculate results.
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

def correct_execution_plan(user_input, intents, invalid_plan, validation_error):
        
    prompt = f"""
    You are an execution-plan correction engine. Your job is to convert the user's
    request into a valid JSON execution plan using the available tools.

    AVAILABLE TOOLS:
    {json.dumps(AVAILABLE_TOOLS)}

    CURRENT USER REQUEST:
    {user_input}

    CLASSIFIED INTENTS:
    {intents}

    INVALID PLAN:
    {json.dumps(invalid_plan)}

    VALIDATION ERROR:
    {str(validation_error)}

    Correct the invalid execution plan using the validation error.

    IMPORTANT RULES:
    - The classified intents are authoritative. Do not change them.
    - Generate a plan that supports all applicable classified intents.
    - A request may require multiple tools and multiple execution steps.
    - For weather, use only get_weather_by_city.
    - For calculation, use only calculator.
    - For temperature_conversion, use only convert_temperature.
    - Every execution step must use a tool allowed by at least one classified intent.
    - Do not use tools that are not allowed by the classified intents.
    - If the only classified intent is unsupported, return an empty steps list and unsupported=true.
    - Do not mark a request unsupported if it has supported classified intents.
    - Preserve the original user's intent.
    - Use only available tools and their defined arguments.
    - Do not introduce unrelated operations.
    - "unsupported" is a classification marker, not an executable intent.
    - Never generate an execution step for an unsupported operation.
    - When supported and unsupported intents are mixed, generate steps
    only for the supported operations.
    - Do not invent calculations, conversions, weather requests, or
    other operations that the user did not explicitly request.
    - Every execution step must correspond to an operation explicitly
    requested by the user.
    - Do not interpret unsupported operations as a reason to invent
    a substitute operation.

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

    If the classified intents contain only "unsupported", return:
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

    Classify the CURRENT USER REQUEST into all applicable categories.

    Available categories:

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

    - Identify ALL applicable intents in the current user request.
    - A request may contain multiple independent tasks requiring different tools.
    - Return multiple categories when the request requires multiple capabilities.
    - Do not return duplicate categories.
    - Classify the current request, not previous requests.
    - Use conversation history to understand references such as "that result",
      "add 50 to it", or "convert that to Fahrenheit".
    - Use tool result history when a follow-up refers to a previous tool result.
    - Do not classify a request based only on unrelated previous requests.
    - Do not assume an unsupported request is supported just because a
    previous request used an available tool.
    - Identify unsupported operations separately from supported operations.
    - Return "unsupported" alongside supported categories when the request
    contains both supported and unsupported operations.
    - Return ["unsupported"] only when the entire request is unsupported.
    - Do not infer or invent operations that the user did not explicitly request.

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}

    CURRENT USER REQUEST:
    {user_input}

    OUTPUT FORMAT:

    Return a valid JSON array containing only category names.

    Examples:
    ["weather"]
    ["calculation"]
    ["temperature_conversion"]
    ["weather", "temperature_conversion"]
    ["weather", "calculation"]
    ["unsupported"]
    ["weather", "unsupported"]
    ["calculation", "unsupported"]
    ["weather", "calculation", "unsupported"]

    Do not return explanations, Markdown, or additional text.
    """

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "You are an intent classification engine. Return only a valid JSON array of applicable intent categories."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False
    }

    response = call_llm(payload)

    return json.loads(response["message"]["content"].strip())
