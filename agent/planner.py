"""Parse and constrain Ollama's proposed single-action plan."""
import json
import re

ACTIONS = {"click", "double_click", "type", "hotkey", "scroll", "wait", "done"}

def parse_plan(raw: str) -> dict:
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("Planner did not return a JSON object.")
    plan = json.loads(match.group(0))
    if not isinstance(plan, dict) or plan.get("action") not in ACTIONS:
        raise ValueError("Planner returned an unsupported action.")
    if not isinstance(plan.get("args", {}), dict):
        raise ValueError("Action args must be an object.")
    plan.setdefault("reason", "No reason supplied")
    plan.setdefault("args", {})
    return plan
