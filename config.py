import os
from dotenv import load_dotenv

load_dotenv()

def get_int_env(name, default):
    value = os.getenv(name, str(default))
    try:
        return int(value)
    except ValueError:
        raise ValueError(
            f"Invalid value for {name}: expected an integer, got '{value}'"
        )

CIRCUIT_BREAKER_FAILURE_MODE = os.getenv(
    "CIRCUIT_BREAKER_FAILURE_MODE", "attempt"
)

CIRCUIT_BREAKER_FAILURE_THRESHOLD = get_int_env(
    "CIRCUIT_BREAKER_FAILURE_THRESHOLD", 3
)

CIRCUIT_BREAKER_RECOVERY_TIMEOUT = get_int_env(
    "CIRCUIT_BREAKER_RECOVERY_TIMEOUT", 30
)

MAX_LLM_RETRIES = get_int_env("MAX_LLM_RETRIES", 2)
MAX_PLAN_CORRECTIONS = get_int_env("MAX_PLAN_CORRECTIONS", 2)
MAX_STEP_RETRIES = get_int_env("MAX_STEP_RETRIES", 2)

if CIRCUIT_BREAKER_FAILURE_MODE not in ("attempt", "execution"):
    raise ValueError(
        "CIRCUIT_BREAKER_FAILURE_MODE must be 'attempt' or 'execution'"
    )

if CIRCUIT_BREAKER_FAILURE_THRESHOLD <= 0:
    raise ValueError("CIRCUIT_BREAKER_FAILURE_THRESHOLD must be greater than 0")

if CIRCUIT_BREAKER_RECOVERY_TIMEOUT <= 0:
    raise ValueError("CIRCUIT_BREAKER_RECOVERY_TIMEOUT must be greater than 0")

if MAX_LLM_RETRIES < 0:
    raise ValueError("MAX_LLM_RETRIES cannot be negative")

if MAX_PLAN_CORRECTIONS < 0:
    raise ValueError("MAX_PLAN_CORRECTIONS cannot be negative")

if MAX_STEP_RETRIES < 0:
    raise ValueError("MAX_STEP_RETRIES cannot be negative")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")

MAX_WORKERS = 4

DATABASE_URL = os.getenv("DATABASE_URL")

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")