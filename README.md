# AI Weather Agent

A Python-based AI agent built using Ollama, Qwen 2.5 3B, and LangGraph.

This project explores how LLMs interact with tools, generate structured execution plans, manage conversation context, and execute multi-step tasks. It also demonstrates how Python can control tool execution, validate LLM-generated plans, and handle failures reliably.

## Tech Stack

- Python
- Ollama
- Qwen 2.5 3B
- LangGraph
- JSON
- HTTP APIs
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
- LangGraph-based agent orchestration.
- Separate planner, execution, and response nodes.
- Shared agent state managed through LangGraph.
- Structured plan generation and validation.
- Automatic plan correction when validation fails.
- Multi-step execution and dependency resolution.
- Conversation history and contextual follow-up requests.
- Tool argument validation and normalization.
- Graceful handling of execution failures.
- Automatic retries for transient tool failures.
- Exponential backoff with full jitter.
- Execution deadlines and timeout propagation.
- Circuit breakers for external tool failures.

## Architecture

The current agent follows a planner → execution → response workflow.

1. **User request:** The user submits a request.
2. **Planner node:** The LLM interprets the request and generates a structured JSON execution plan.
3. **Plan validation:** Python validates the plan structure, intent, tools, and arguments. Invalid plans can be sent for correction.
4. **Execution node:** Python executes the validated steps and resolves dependencies.
5. **Reliability handling:** Execution applies retries, timeouts, and circuit breakers where appropriate.
6. **Response node:** The LLM generates a user-facing response using the execution results.
7. **State management:** LangGraph maintains conversation history, tool-result history, plans, and execution status.

### Execution Plan Example

**User request:**

Convert 100 Celsius to Fahrenheit, then add 50.

**Generated execution plan:**

```json
{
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
  "unsupported": false
}
```

Python executes the steps sequentially and resolves dependencies between them.

The first step converts 100°C to 212°F. The second step uses that result and adds 50, producing 262.

## Execution Reliability

The current implementation includes several mechanisms to make tool execution more reliable.

### 1. Argument Validation

- Validates required arguments.
- Checks argument types.
- Validates allowed values.
- Normalizes supported aliases such as `c`, `f`, and `k`.

### 2. Automatic Retries

- Retries transient tool failures.
- Limits retries to avoid indefinite execution.
- Uses exponential backoff with full jitter.
- Distinguishes transient failures from permanent failures.

### 3. Execution Timeouts

- Uses a shared execution deadline.
- Propagates the remaining time to external API calls.
- Prevents starting additional work after the deadline expires.
- Detects execution that exceeds the deadline.

### 4. Circuit Breakers

The circuit breaker protects external services from repeated failures.

It implements three states:

| State | Behavior |
|---|---|
| CLOSED | Allows requests and tracks consecutive failures |
| OPEN | Rejects requests after the failure threshold is reached |
| HALF_OPEN | Allows a single test request after the recovery period |

Current configuration:
- Failure threshold: 3 consecutive failures.
- Recovery timeout: 30 seconds.
- Successful recovery request: Closes the circuit.
- Failed recovery request: Reopens the circuit.

Circuit breakers are registered independently for tools that need external-service protection.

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
├── execution.py
├── tools.py
├── config.py
│
├── state.py
├── nodes.py
├── graph.py
│
├── exceptions.py
├── circuit_breaker.py
├── circuit_registry.py
│
├── test_tools.py
├── test_circuit_breaker.py
├── test_execution.py
├── test_planning.py
├── test_agent.py
├── test_config.py
├── test_llm.py
│
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

| File | Responsibility |
|---|---|
| `main.py` | Current LangGraph agent entry point |
| `main_v1.py` | Original native tool-calling implementation |
| `main_v2.py` | Structured execution planning implementation |
| `llm.py` | Ollama communication and LLM interactions |
| `planning.py` | Execution-plan generation and validation |
| `schemas.py` | Tool argument schemas |
| `execution.py` | Argument validation, dependency resolution, retries, and tool execution |
| `tools.py` | Python tool implementations and external API integrations |
| `state.py` | LangGraph agent state definition |
| `nodes.py` | Planner, execution, and response nodes |
| `graph.py` | LangGraph workflow construction and routing |
| `exceptions.py` | Custom execution exceptions |
| `circuit_breaker.py` | Circuit breaker state and transition logic |
| `circuit_registry.py` | Registry of circuit breakers assigned to tools |
| `config.py` | Environment variables and application configuration |
| `test_*.py` | Automated tests for tools, execution, planning, configuration, and agent workflows |

## Prerequisites

- Python 3.12
- Ollama
- Qwen 2.5 3B model

## Setup

Pull the model:

```bash
ollama pull qwen2.5:3b
```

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

Run tests:

```bash
pytest
```

Make sure Ollama is running before starting the agent.

Run Version 1:

```bash
python main_v1.py
```

Run Version 2:

```bash
python main_v2.py
```

Run Version 3 (current implementation):

```bash
python main.py
```

## Configuration

The agent supports the following environment variables, which can be configured in a `.env` file:

| Variable | Default | Description |
|---|---|---|
| `CIRCUIT_BREAKER_FAILURE_MODE` | `attempt` | Determines when circuit-breaker failures are counted. Accepts `attempt` or `execution`. |
| `CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `3` | Number of failures required to open the circuit. |
| `CIRCUIT_BREAKER_RECOVERY_TIMEOUT` | `30` | Time in seconds before an OPEN circuit transitions to HALF_OPEN. |
| `MAX_RETRIES` | `2` | Maximum number of retries for transient tool failures. |

Example `.env` configuration:

```env
CIRCUIT_BREAKER_FAILURE_MODE=execution
CIRCUIT_BREAKER_FAILURE_THRESHOLD=3
CIRCUIT_BREAKER_RECOVERY_TIMEOUT=30
MAX_RETRIES=2
```

## Learning Objectives

This project explores:

- LLM and agent responsibilities.
- Native LLM tool calling.
- Structured execution plans.
- Python-controlled tool execution.
- Multi-step task execution.
- Dependency resolution between execution steps.
- Conversation history and contextual references.
- LangGraph orchestration and state management.
- Plan validation and correction.
- Error handling and retry strategies.
- Exponential backoff and jitter.
- Execution deadlines and timeout propagation.
- Circuit breaker patterns and failure isolation.

## Roadmap

### Version 1.0 — MVP

- [x] Integrate Qwen 2.5 3B using Ollama.
- [x] Implement calculator, weather, and temperature conversion tools.
- [x] Implement intent classification.
- [x] Generate structured execution plans.
- [x] Validate plans and tool arguments.
- [x] Implement plan correction.
- [x] Support multi-step execution and step dependencies.
- [x] Integrate LangGraph for agent orchestration.
- [x] Maintain conversation history and tool execution history.
- [x] Support follow-up requests using previous results.
- [x] Handle unsupported requests.
- [x] Handle tool execution failures gracefully.
- [x] Implement automatic retries for transient failures.
- [x] Implement retry limits and exponential backoff with jitter.
- [x] Implement execution timeouts and deadline propagation.
- [x] Implement circuit breakers for external tool failures.
- [x] Add automated tests for core workflows.
- [x] Refactor and clean up the codebase.
- [x] Document architecture and setup instructions.
- [x] Perform end-to-end testing.
- [ ] Release Version 1.0.

### Future Enhancements

- [ ] Improve structured planning reliability, especially for complex mathematical expressions.
- [ ] Improve conversation memory and context management.
- [ ] Support asynchronous tool execution.
- [ ] Integrate external tools through Model Context Protocol (MCP).
- [ ] Add more tools and capabilities.
- [ ] Explore graceful degradation and recovery strategies.

## Key Design Principle

**The LLM proposes; the agent disposes.**

The LLM is responsible for understanding user requests and proposing execution plans. Python remains responsible for validating those plans, managing state, resolving dependencies, and executing tools safely.

This separation makes the agent more predictable, testable, and extensible.