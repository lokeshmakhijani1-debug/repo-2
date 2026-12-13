# Live desktop input intentionally disabled during verification.
def execute(plan: dict) -> str:
    raise RuntimeError("Live desktop execution is disabled; actions are preview-only.")
