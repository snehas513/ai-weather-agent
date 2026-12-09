# AI Weather Agent

A Python-based AI agent built using Ollama and Qwen 2.5 3B. The project explores how LLMs interact with tools, generate execution plans, manage conversation context, and execute multi-step tasks.

## Tech Stack

- Python
- Ollama
- Qwen 2.5 3B
- JSON
- HTTP API (`/api/chat`)

## Project Versions

This project contains two implementations that demonstrate the evolution of an AI agent architecture.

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

**File:** `main.py`

The second implementation introduces a structured JSON execution-plan architecture.

Instead of relying on native tool calling, the LLM generates a JSON execution plan. Python validates and executes the requested operations.

Features:
- LLM-generated JSON execution plans.
- Python-controlled tool execution.
- Support for multiple sequential operations.
- Dependency resolution using `from_step` references.
- Conversation history across user requests.
- Separate structured tool-result history.
- Final response generation using execution results.

#### Architecture

1. User submits a request.
2. Python provides conversation history and tool-result history to the LLM.
3. LLM generates a structured JSON execution plan.
4. Python interprets and executes the plan.
5. Execution results are stored in tool-result history.
6. LLM generates the final response.

#### Example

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
        "a": {"from_step": "step_1"},
        "b": 50,
        "operation": "add"
      }
    }
  ],
  "unsupported": false
}
```

Python executes the steps sequentially and resolves dependencies between them.

## Available Tools

| Tool | Description |
|---|---|
| `get_weather_by_city` | Retrieves current weather for a city |
| `calculator` | Performs addition, subtraction, multiplication and division |
| `convert_temperature` | Converts between Celsius and Fahrenheit |

## Project Structure

```text
ai-weather-agent/
│
├── main.py
├── main_v1.py
├── schemas.py
├── execution.py
└── tools.py
```

| File | Responsibility |
|---|---|
| `main.py` | Version 2 agent entry point |
| `main_v1.py` | Version 1 implementation |
| `schemas.py` | Tool definitions |
| `execution.py` | Argument validation, dependency resolution and tool execution |
| `tools.py` | Python tool implementations |

## Prerequisites

- Python 3
- Ollama
- Qwen 2.5 3B model

## Setup

Pull the model:

```bash
ollama pull qwen2.5:3b
```

Clone the repository:

```bash
git clone <your-repository-url>
cd ai-weather-agent
```

Run Version 1:

```bash
python main_v1.py
```

Run Version 2:

```bash
python main.py
```

Make sure Ollama is running before starting either implementation.

## Learning Objectives

This project explores:

- LLM and agent responsibilities.
- Tool calling and tool execution.
- Structured execution plans.
- Multi-step tool dependencies.
- Conversation history and contextual references.
- Python-controlled execution.
- Separation of planning and execution responsibilities.

## Future Exploration

- LangGraph for agent orchestration and state management.
- MCP for standardized tool integration.
- Improved plan validation.
- More reliable historical result identification.
- Better handling of complex multi-step workflows.
