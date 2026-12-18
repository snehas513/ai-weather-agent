import logging
import time

from exceptions import (
    ExecutionTimeoutError
)

from execution.step_executor import execute_step
from concurrent.futures import ThreadPoolExecutor, as_completed

from config import MAX_WORKERS

logger = logging.getLogger(__name__)

def get_step_dependencies(step):
    dependencies = set()

    for value in step["arguments"].values():
        if isinstance(value, dict) and "from_step" in value:
            dependencies.add(value["from_step"])

    return dependencies

def get_ready_steps(steps, completed_steps, pending_steps):
    ready_steps = []

    for step in steps:
        step_id = step["id"]

        if step_id not in pending_steps:
            continue

        dependencies = get_step_dependencies(step)

        if dependencies.issubset(completed_steps):
            ready_steps.append(step)

    return ready_steps

def execute_steps_concurrently(ready_steps, results, deadline):
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {}

        for step in ready_steps:
            step_results = results.copy()
            
            future = executor.submit(
                execute_step,
                step,
                step_results,
                deadline
            )

            futures[future] = (step, step_results)

        completed = {}

        for future in as_completed(futures):
            step, step_results = futures[future]

            try:
                completed[step["id"]] = {
                    "success": True,
                    "result": future.result(),
                    "step_data": step_results[step["id"]]
                }
            except Exception as error:
                completed[step["id"]] = {
                    "success": False,
                    "error": str(error)
                }

        return completed
    
def execute_plan(steps, timeout=60):
    results = {}
    deadline = time.monotonic() + timeout

    pending_steps = {step["id"] for step in steps}
    completed_steps = set()
    failed_steps = {}

    while pending_steps:
        ready_steps = get_ready_steps(
            steps,
            completed_steps,
            pending_steps
        )

        if not ready_steps:
            break

        completed = execute_steps_concurrently(
            ready_steps,
            results,
            deadline
        )

        for step_id, outcome in completed.items():
            pending_steps.remove(step_id)

            if outcome["success"]:
                results[step_id] = outcome["step_data"]
                completed_steps.add(step_id)
            else:
                failed_steps[step_id] = outcome["error"]

    skipped_steps = {}

    for step in steps:
        step_id = step["id"]

        if step_id not in pending_steps:
            continue

        dependencies = get_step_dependencies(step)
        blocked_dependencies = dependencies.intersection(
            set(failed_steps) | set(skipped_steps)
        )

        skipped_steps[step_id] = {
            "reason": "Dependency failed",
            "failed_dependencies": list(blocked_dependencies)
        }

    success = not failed_steps and not skipped_steps

    return {
        "success": success,
        "results": results,
        "failed_steps": failed_steps,
        "skipped_steps": skipped_steps
    }
