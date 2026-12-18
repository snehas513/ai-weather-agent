import json
import logging
import urllib.request
from urllib.error import HTTPError, URLError
import time

from config import GROQ_API_KEY, MAX_RETRIES
from exceptions import TransientToolError, PermanentToolError, SemanticReviewError
from schemas import weather_tool, calculator_tool, temperature_tool

logger = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL = "openai/gpt-oss-120b"

AVAILABLE_TOOLS = [
    weather_tool,
    calculator_tool,
    temperature_tool
]

def call_llm(prompt, json_mode=False):
    if not GROQ_API_KEY:
        raise PermanentToolError("GROQ_API_KEY environment variable is not set.")

    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ]
    }

    if json_mode:
        payload["response_format"] = {
            "type": "json_object"
        }

    request = urllib.request.Request(
        GROQ_URL,
        data=json.dumps(payload).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "User-Agent": "AI-Weather-Agent/1.0"
        },
        method="POST"
    )

    for attempt in range(MAX_RETRIES + 1):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.loads(response.read())

        except HTTPError as error:
            error_body = error.read().decode("utf-8", errors="replace")
            logger.error(
                "Groq API error: HTTP %s - %s",
                error.code,
                error_body
            )

            if error.code in (408, 429) or 500 <= error.code < 600:
                retry_after = error.headers.get("Retry-After") if error.headers else None

                try:
                    retry_delay = float(retry_after) if retry_after else 2 ** (attempt + 1)
                except ValueError:
                    retry_delay = 2 ** (attempt + 1)

                transient_error = TransientToolError(
                    f"Groq API temporarily unavailable: {error_body}"
                )

            else:
                raise PermanentToolError(
                    f"Groq API request failed: {error_body}"
                ) from error

        except (TimeoutError, URLError, json.JSONDecodeError) as error:
            retry_delay = 2 ** (attempt + 1)
            transient_error = TransientToolError(str(error))

        if attempt == MAX_RETRIES:
            logger.error("Groq API retries exhausted.")
            raise transient_error

        logger.warning(
            "Groq API transient failure. Retry %s/%s in %.2f seconds.",
            attempt + 1,
            MAX_RETRIES,
            retry_delay
        )

        time.sleep(retry_delay)

def generate_execution_plan(user_input, conversation_history, tool_result_history):

    prompt = f"""
    You are an execution planner. Your job is to extract every requested
    operation and generate a valid JSON execution plan using the available tools.

    AVAILABLE TOOLS:
    {json.dumps(AVAILABLE_TOOLS)}

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}

    CURRENT USER REQUEST:
    {user_input}

    OPERATION EXTRACTION RULES:

    1. Identify EVERY individual operation explicitly requested
       in the current user request.

    2. Include both supported and unsupported operations.

    3. Each operation must contain exactly two keys:
       - description: concise description of the requested operation.
       - supported: boolean indicating whether AVAILABLE TOOLS can handle it.

    4. Determine support based on tool capability, not whether
       execution will succeed with the supplied values.

    5. Calculator supports addition, subtraction, multiplication,
       and division for all numeric operands.

    6. Division by zero is still a supported calculation.
       Always generate a calculator execution step for division
       by zero. Do not classify it as unsupported.
       The calculator will handle the execution error.

    7. Do not combine independent operations into one operation entry.

    EXECUTION PLAN RULES:

    1. Create execution steps for every supported operation.
    2. Do not create execution steps for unsupported operations.
    3. Use only the available tools.
    4. Use exact tool names and argument names from their definitions.
    5. Each step must contain exactly: id, tool, arguments.
    6. Use sequential step IDs: step_1, step_2, step_3, etc.
    7. If the request requires multiple dependent operations,
       create separate steps in execution order.
    8. Each step must reference only results from earlier steps
       in the CURRENT execution plan.
    9. Never invent a calculation or tool operation to fill the plan.

    DEPENDENCY RULES:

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

    - Examples demonstrate structure only.
    - Never copy tools, numbers, operations, or steps from examples
      unless explicitly required by the current user request.

    PARTIALLY SUPPORTED REQUESTS:

    When a request contains both supported and unsupported operations:

    - Include every requested operation in operations.
    - Mark each operation's supported field correctly.
    - Add every unsupported operation's description to
      unsupported_operations.
    - Set unsupported=false because at least one operation is supported.
    - Never discard valid supported steps because another task is unsupported.

    FULLY UNSUPPORTED REQUESTS:

    - Include every requested operation in operations.
    - Mark all operations as supported=false.
    - Return an empty steps array.
    - Set unsupported=true.
    - Include all operation descriptions in unsupported_operations.

    OUTPUT FORMAT:

    Always return a JSON object with exactly four top-level keys:

    - operations
    - steps
    - unsupported
    - unsupported_operations

    Example of a partially supported request:

    {{
        "operations": [
            {{
                "description": "Calculate 20 + 30",
                "supported": true
            }},
            {{
                "description": "Translate Hello into French",
                "supported": false
            }}
        ],
        "steps": [
            {{
                "id": "step_1",
                "tool": "calculator",
                "arguments": {{
                    "a": 20,
                    "b": 30,
                    "operation": "add"
                }}
            }}
        ],
        "unsupported": false,
        "unsupported_operations": [
            "Translate Hello into French"
        ]
    }}

    CONSISTENCY RULES:

    - Every requested operation must appear in operations.
    - Unsupported operations must not have execution steps.
    - unsupported_operations must contain exactly the descriptions
      of operations marked supported=false.
    - unsupported must be true if and only if no requested operation
      is supported.
    - Never classify division by zero as an unsupported operation.
    - Never classify invalid inputs or execution errors as unsupported.

    Return only valid JSON.
    Do not include explanations or Markdown outside the JSON.
    """

    response = call_llm(prompt, json_mode=True)
    content = extract_response_text(response)

    logger.debug("Raw planner response: %s", content)

    return parse_json_response(content)

def generate_final_response(user_input, plan, results, unsupported_operations):

    prompt = f"""
    You are a helpful assistant responsible for explaining
    the results of an AI agent's tool execution.

    USER REQUEST:
    {user_input}

    EXECUTION PLAN:
    {json.dumps(plan)}

    EXECUTION RESULTS:
    {json.dumps(results)}

    INSTRUCTIONS:

    1. Explain execution results clearly and concisely.
    2. Report only results present in execution_results. Never invent,
    recalculate, or assume results.
    3. Clearly distinguish successful, failed, and unexecuted operations.
    4. Explain failures using the provided error information.
    5. Report successful results even when other operations fail.
    6. Do not claim an operation succeeded if its result is missing.
    7. Do not mention unsupported operations; Python reports them separately.

    Return a concise, natural-language response.
    Return a concise, natural-language response.
    """

    try:
        response = call_llm(prompt)
        content = extract_response_text(response)

    except TransientToolError:
        logger.warning(
            "LLM response generation failed. Using deterministic fallback."
        )
        content = generate_fallback_response(results)

    response_parts = []

    if content.strip():
        response_parts.append(content.strip())

    # Unsupported operations are reported deterministically by Python.
    if unsupported_operations:
        response_parts.append(
            "I couldn't handle the following operations:\n- "
            + "\n- ".join(unsupported_operations)
        )

    if not response_parts:
        return "Sorry, I couldn't complete your request."

    return "\n\n".join(response_parts)

def correct_execution_plan(user_input, invalid_plan, validation_error):

    prompt = f"""
    You are an execution-plan correction engine.

    Your job is to rebuild a valid JSON execution plan using the
    original user request and the available tools.

    AVAILABLE TOOLS:
    {json.dumps(AVAILABLE_TOOLS)}

    CURRENT USER REQUEST:
    {user_input}

    INVALID PLAN (may contain malformed JSON):
    {json.dumps(invalid_plan)}

    VALIDATION ERROR:
    {str(validation_error)}

    REBUILD THE PLAN FROM THE ORIGINAL USER REQUEST:

    1. Identify every explicitly requested operation.
    2. Include both supported and unsupported operations.
    3. Match each operation against the capabilities of AVAILABLE_TOOLS.
    4. Create execution steps for every supported operation.
    5. Do not create steps for unsupported operations.
    6. Never preserve unrelated steps from the invalid plan.
    7. Never invent operations to satisfy the request.

    OPERATION STRUCTURE:

    Each operation must contain exactly two keys:
    - description: concise description of the requested operation.
    - supported: boolean indicating whether available tools can handle it.

    EXECUTION PLAN RULES:

    - Use only available tools and their defined arguments.
    - Every step must correspond to an explicitly requested, supported operation.
    - Include all supported operations, even when other operations are unsupported.
    - Never invent operations to satisfy the request.
    - Addition, subtraction, multiplication, and division are supported.
    - Division by zero is an execution error, not an unsupported operation.
    - Invalid input values or execution errors do not make an operation unsupported.

    STEP STRUCTURE:

    - Every step must contain exactly these three keys:
      id, tool, arguments.
    - The id must follow the format step_1, step_2, etc.
    - The tool must be an exact available tool name.
    - arguments must contain the arguments defined for that tool.

    OUTPUT FORMAT:

    Return a JSON object with exactly four keys:
    - operations
    - steps
    - unsupported
    - unsupported_operations

    CONSISTENCY RULES:

    - Every requested operation must appear in operations.
    - Unsupported operations must not have execution steps.
    - unsupported_operations must contain exactly the descriptions
      of operations marked supported=false.
    - unsupported must be true only when no requested operation is supported.
    - If at least one supported operation exists, unsupported=false.

    Return only valid JSON.
    """

    response = call_llm(prompt, json_mode=True)
    content = extract_response_text(response)

    logger.debug("Raw correction response: %s", content)

    return parse_json_response(content)

def review_execution_plan(user_input, plan, conversation_history, tool_result_history):

    prompt = f"""
    You are an execution-plan semantic reviewer.

    Your job is to determine whether the generated execution plan
    accurately represents the original user request.

    AVAILABLE TOOLS:
    {json.dumps(AVAILABLE_TOOLS)}

    CONVERSATION HISTORY:
    {json.dumps(conversation_history)}

    TOOL RESULT HISTORY:
    {json.dumps(tool_result_history)}
    
    ORIGINAL USER REQUEST:
    {user_input}

    GENERATED EXECUTION PLAN:
    {json.dumps(plan)}

    REVIEW CHECKS:

    1. Every requested operation is represented; no unrelated operations exist.
    2. All numbers, operands, operators, mathematical precedence,
    parentheses, and operation ordering are correct.
    3. Step dependencies reference the correct results.
    4. Supported and unsupported operations are classified correctly.
    5. Unsupported operations have no execution steps.
    6. For follow-up requests, use relevant conversation and tool-result
    history to identify previous results.
    7. A historical result may be used as a literal operand when it is
    the actual recorded result. Do not require from_step references
    for previous requests.

    IMPORTANT:

    - Evaluate the actual execution steps and arguments against the
    original request and relevant history.
    - Do not correct or rewrite the plan.
    - Structural validity alone does not establish semantic correctness.

    OUTPUT FORMAT:

    Return only a JSON object with exactly two keys:
    - valid: boolean
    - reason: concise explanation of the verdict.

    If the plan is correct, valid must be true.
    If any semantic mismatch exists, valid must be false.

    Return only valid JSON.
    """
    logger.debug("Semantic reviewer prompt characters: %s", len(prompt))
    response = call_llm(prompt, json_mode=True)
    content = extract_response_text(response)

    logger.debug("Raw semantic review response: %s", content)

    try:
        return parse_json_response(content)
    except ValueError as error:
        raise SemanticReviewError(
            f"Invalid semantic review response: {error}"
        ) from error

def extract_response_text(response):

    try:
        content = response["choices"][0]["message"]["content"]

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Empty response content")

        return content

    except (KeyError, IndexError, TypeError, ValueError) as error:
        logger.error("Unexpected Groq response: %s", response)

        raise PermanentToolError(
            "Groq returned an unexpected or empty response."
        ) from error

def parse_json_response(content):
    try:
        return json.loads(content)
    except json.JSONDecodeError as error:
        raise ValueError(
            f"Invalid JSON from Groq: {error}. Raw response: {content}"
        ) from error

def generate_fallback_response(results):
    if not results.get("success") and not results.get("results"):
        return "Sorry, I couldn't complete your request."

    response_parts = []

    for step_id, step_data in results.get("results", {}).items():
        tool_result = step_data.get("result", {})

        if tool_result.get("success"):
            value = tool_result.get("result")
            response_parts.append(f"{step_id}: {value}")
        else:
            error = tool_result.get("error", "Unknown error")
            response_parts.append(f"{step_id} failed: {error}")

    if results.get("failed_steps"):
        for step_id, failure in results["failed_steps"].items():
            response_parts.append(
                f"{step_id} failed: {failure.get('reason', 'Unknown error')}"
            )

    if results.get("skipped_steps"):
        for step_id in results["skipped_steps"]:
            response_parts.append(f"{step_id} was skipped.")

    return "\n".join(response_parts) or "Sorry, I couldn't complete your request."