# AI Weather Agent

A Python-based AI agent built using the Groq API, GPT-OSS 120B, and LangGraph.

This project explores how LLMs interact with tools, generate structured execution plans, manage conversation context, and execute multi-step tasks. It demonstrates how Python can control tool execution, validate LLM-generated plans, manage dependencies, and handle failures reliably.

## Tech Stack

- Python 3.12
- Groq API
- GPT-OSS 120B (`openai/gpt-oss-120b`)
- LangGraph
- JSON
- HTTP APIs
- Pytest
- Standard Python libraries

## Project Versions

This project contains three implementations demonstrating the evolution of an AI agent architecture.

### Version 1 — Basic Tool Calling

**File:** `main_v1.py`

The initial implementation uses Ollama's native tool-calling capability.

Features:
- Integrates Qwen 2.5 3B through Ollama.
- Defines tools for weather lookup, calculations, and temperature conversion.
- Allows the LLM to request tool execution.
- Executes requested Python functions.
- Returns tool results to the LLM for generating responses.

This version demonstrates the basic interaction between an LLM and external tools.

### Version 2 — Structured Execution Planning

**File:** `main_v2.py`

This implementation introduces a structured JSON execution-plan architecture.

Instead of relying on native tool calling, the LLM generates a JSON execution plan. Python validates and executes the requested operations.

Features:
- LLM-generated JSON execution plans.
- Python-controlled tool execution.
- Support for multiple sequential operations.
- Dependency resolution using `from_step` references.
- Conversation history across user requests.
- Separate structured tool-result history.
- Plan validation and correction.
- Final response generation using execution results.

This version demonstrates the separation of planning and execution responsibilities.

### Version 3 — LangGraph Agent with Execution Reliability

**File:** `main.py`

The current implementation builds on structured execution planning and introduces LangGraph for orchestration and additional reliability mechanisms.

Features:
- Groq API integration using GPT-OSS 120B.
- LangGraph-based agent orchestration.
- Separate planner, execution, and response nodes.
- Shared agent state managed through LangGraph.
- Structured plan generation and validation.
- Semantic review of generated execution plans.
- Automatic plan correction when validation fails.
- Multi-step execution and dependency resolution.
- Concurrent execution of independent steps.
- Conversation history and contextual follow-up requests.
- Tool argument validation and normalization.
- Graceful handling of execution failures.
- Automatic retries for transient tool failures.
- Exponential backoff with full jitter.
- Execution deadlines and timeout handling.
- Circuit breakers for external tool failures.
- Deterministic fallback responses when response generation fails.

## Architecture

The current agent follows a planner → execution → response workflow.

1. **User request:** The user submits a request.
2. **Planner node:** The LLM interprets the request and generates a structured JSON execution plan.
3. **Plan validation:** Python validates the plan structure, supported and unsupported operation consistency, and available tools.
4. **Semantic review:** An LLM-based reviewer checks whether the execution plan accurately represents the original request, including relevant historical context.
5. **Plan correction:** Invalid plans can be sent back to the LLM for reconstruction and validation.
6. **Execution node:** Python validates tool arguments, executes the validated steps, and resolves dependencies.
7. **Concurrent execution:** Independent ready steps can execute concurrently, while dependent steps wait for their prerequisites.
8. **Reliability handling:** Execution applies retries, timeouts, and circuit breakers where appropriate.
9. **Response node:** The LLM generates a user-facing response using execution results. A deterministic Python fallback is available if response generation fails.
10. **State management:** LangGraph maintains conversation history, tool-result history, plans, and execution status.

The LLM handles semantic interpretation and proposes execution plans. Python controls validation, state management, dependency resolution, and tool execution.

Semantic review provides an additional check against incorrect plans, rather than assuming structural validity guarantees correct interpretation.

### Execution Plan Example

**User request:**

Convert 100 Celsius to Fahrenheit, then add 50.

**Generated execution plan:**

```json
{
  "operations": [
    {
      "description": "Convert 100 Celsius to Fahrenheit",
      "supported": true
    },
    {
      "description": "Add 50 to the converted temperature",
      "supported": true
    }
  ],
  "steps": [
    {
      "id": "step_1",
      "tool": "convert_temperature",
      "arguments": {
        "value": 100,
        "from_unit": "celsius",
        "to_unit": "fahrenheit"
      }
    },
    {
      "id": "step_2",
      "tool": "calculator",
      "arguments": {
        "a": {
          "from_step": "step_1"
        },
        "b": 50,
        "operation": "add"
      }
    }
  ],
  "unsupported": false,
  "unsupported_operations": []
}
```

Python executes the steps in dependency order and resolves references to previous results.

The first step converts 100°C to 212°F. The second step uses that result and adds 50, producing 262.

## Execution Reliability

The current implementation includes several mechanisms to make tool execution more reliable.

### 1. Plan and Argument Validation

- Validates the generated plan structure.
- Checks operation and supported/unsupported consistency.
- Validates tool names and tool arguments.
- Checks required arguments and argument types.
- Validates allowed values.
- Normalizes supported aliases.
- Validates dependencies between execution steps.
- Uses semantic review to identify mismatches between the request and generated plan.

### 2. Automatic Retries

- Retries transient tool failures.
- Limits retries to avoid indefinite execution.
- Uses exponential backoff with full jitter.
- Distinguishes transient failures from permanent failures.

### 3. Concurrent Execution

- Identifies independent execution steps.
- Executes ready steps concurrently using `ThreadPoolExecutor`.
- Waits for dependencies before executing dependent steps.
- Tracks individual step results and failures.
- Skips steps whose dependencies have failed.

### 4. Execution Timeouts

- Uses a shared execution deadline.
- Checks the remaining execution time before starting additional work.
- Detects execution that exceeds the deadline.
- Prevents additional execution after the deadline expires.

### 5. Circuit Breakers

The circuit breaker protects external services from repeated failures.

It implements three states:

| State | Behavior |
|---|---|
| CLOSED | Allows requests and tracks failures |
| OPEN | Rejects requests after the failure threshold is reached |
| HALF_OPEN | Allows a test request after the recovery period |

Current configuration:

- Failure threshold: 3 failures.
- Recovery timeout: 30 seconds.
- Successful recovery request: Closes the circuit.
- Failed recovery request: Reopens the circuit.

Circuit breakers are registered independently for tools that need external-service protection.

### 6. Response Fallback

- Uses execution results as the source of truth.
- Avoids inventing or recalculating tool results.
- Reports successful operations even when other operations fail.
- Includes failure and skipped-step information.
- Generates a deterministic response when the LLM response-generation call fails.

## Available Tools

| Tool | Description |
|---|---|
| `get_weather_by_city` | Retrieves current weather for a city |
| `calculator` | Performs addition, subtraction, multiplication, and division |
| `convert_temperature` | Converts between Celsius and Fahrenheit |

## Project Structure

```text
ai-weather-agent/
│
├── main.py
├── main_v1.py
├── main_v2.py
│
├── llm.py
├── planning.py
├── schemas.py
├── tools.py
├── config.py
│
├── execution/
│   ├── __init__.py
│   ├── argument_resolver.py
│   ├── validators.py
│   ├── step_executor.py
│   └── scheduler.py
│
├── state.py
├── nodes.py
├── graph.py
│
├── exceptions.py
├── circuit_breaker.py
├── circuit_registry.py
│
├── tests/
│   ├── test_tools.py
│   ├── test_circuit_breaker.py
│   ├── test_execution.py
│   ├── test_planning.py
│   ├── test_agent.py
│   ├── test_config.py
│   └── test_llm.py
│
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

### Key Files and Responsibilities

| File / Package | Responsibility |
|---|---|
| `main.py` | Current LangGraph agent entry point |
| `main_v1.py` | Original native tool-calling implementation |
| `main_v2.py` | Structured execution planning implementation |
| `llm.py` | Groq API communication and LLM interactions |
| `planning.py` | Execution-plan generation, validation, semantic review, and correction |
| `schemas.py` | Tool definitions and argument schemas |
| `execution/` | Argument resolution, validation, step execution, and scheduling |
| `execution/scheduler.py` | Dependency-aware concurrent execution |
| `tools.py` | Python tool implementations and external API integrations |
| `state.py` | LangGraph agent state definition |
| `nodes.py` | Planner, execution, and response nodes |
| `graph.py` | LangGraph workflow construction and routing |
| `exceptions.py` | Custom execution exceptions |
| `circuit_breaker.py` | Circuit breaker state and transition logic |
| `circuit_registry.py` | Registry of circuit breakers assigned to tools |
| `config.py` | Environment variables and application configuration |
| `tests/` | Automated tests for tools, execution, planning, configuration, and agent workflows |

## Prerequisites

- Python 3.12
- Groq API key

## Setup

Clone the repository:

```bash
git clone https://github.com/snehas513/ai-weather-agent
cd ai-weather-agent
```

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install runtime dependencies:

```bash
pip install -r requirements.txt
```

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Configure your Groq API key as an environment variable:

```bash
export GROQ_API_KEY="your_groq_api_key"
```

Alternatively, configure it in a `.env` file if your application environment loads that file.

Run tests:

```bash
pytest
```

Start Version 1:

```bash
python main_v1.py
```

Start Version 2:

```bash
python main_v2.py
```

Start Version 3 (current implementation):

```bash
python main.py
```

## Configuration

The current implementation uses the Groq API with the following model:

```text
openai/gpt-oss-120b
```

The following environment variables configure the application:

| Variable | Default | Description |
|---|---|---|
| `GROQ_API_KEY` | None | API key used to authenticate with Groq |
| `CIRCUIT_BREAKER_FAILURE_MODE` | `attempt` | Determines when circuit-breaker failures are counted. Accepts `attempt` or `execution`. |
| `CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `3` | Number of failures required to open the circuit |
| `CIRCUIT_BREAKER_RECOVERY_TIMEOUT` | `30` | Time in seconds before an OPEN circuit transitions to HALF_OPEN |
| `MAX_LLM_RETRIES` | `2` | Maximum retries for transient LLM/API failures |
| `MAX_PLAN_CORRECTIONS` | `2` | Maximum attempts to correct an invalid execution plan |
| `MAX_STEP_RETRIES` | `2` | Maximum retries for transient tool execution failures |

Example configuration:

```env
GROQ_API_KEY=your_groq_api_key
CIRCUIT_BREAKER_FAILURE_MODE=execution
CIRCUIT_BREAKER_FAILURE_THRESHOLD=3
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=30
MAX_LLM_RETRIES=2
MAX_PLAN_CORRECTIONS=2
MAX_STEP_RETRIES=2
```

Keep API keys private and do not commit them to version control.

## Learning Objectives

This project explores:

- LLM and agent responsibilities.
- Native LLM tool calling.
- Structured execution plans.
- Python-controlled tool execution.
- Multi-step task execution.
- Dependency resolution between execution steps.
- Concurrent execution of independent tasks.
- Conversation history and contextual references.
- LangGraph orchestration and state management.
- Semantic plan validation and correction.
- Error handling and retry strategies.
- Exponential backoff and jitter.
- Execution deadlines and timeout handling.
- Circuit breaker patterns and failure isolation.
- Deterministic response fallbacks.

## Roadmap

### Version 1.0 — MVP

- [x] Integrate an LLM for tool interaction.
- [x] Implement calculator, weather, and temperature conversion tools.
- [x] Generate structured execution plans.
- [x] Validate plans and tool arguments.
- [x] Implement semantic plan review.
- [x] Implement plan correction.
- [x] Support multi-step execution and step dependencies.
- [x] Integrate LangGraph for agent orchestration.
- [x] Maintain conversation history and tool execution history.
- [x] Support follow-up requests using previous results.
- [x] Handle unsupported requests.
- [x] Handle tool execution failures gracefully.
- [x] Implement automatic retries for transient failures.
- [x] Implement retry limits and exponential backoff with jitter.
- [x] Implement execution timeouts and deadline handling.
- [x] Implement circuit breakers for external tool failures.
- [x] Support concurrent execution of independent steps.
- [x] Implement deterministic response fallbacks.
- [x] Add automated tests for core workflows.
- [x] Refactor and clean up the codebase.
- [x] Document architecture and setup instructions.
- [x] Perform end-to-end testing.
- [x] Create Version 1.0 release.

Latest test status: **169 tests passing.**

### Future Enhancements

- [ ] Improve structured planning reliability, especially for complex mathematical expressions.
- [ ] Optimize LLM prompt sizes and token usage.
- [ ] Improve conversation memory and selective context management.
- [ ] Explore asynchronous tool execution.
- [ ] Integrate external tools through Model Context Protocol (MCP).
- [ ] Add more tools and capabilities.
- [ ] Explore graceful degradation and recovery strategies.

## Key Design Principle

**The LLM proposes; the agent disposes.**

The LLM is responsible for understanding user requests and proposing execution plans. Python remains responsible for validating plan structure, managing state, resolving dependencies, validating arguments, and executing tools safely.

This separation makes the agent more predictable, testable, and extensible.
