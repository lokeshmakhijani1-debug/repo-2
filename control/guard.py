"""Fail-closed validation for desktop actions."""
# Only common, low-risk navigation/editing shortcuts are permitted.
SAFE_HOTKEYS = {
    ("ctrl", "a"), ("ctrl", "c"), ("ctrl", "f"), ("ctrl", "l"),
    ("ctrl", "v"), ("ctrl", "x"), ("ctrl", "z"), ("ctrl", "y"),
    ("alt", "tab"), ("shift", "tab"),
}
MAX_TYPE_CHARS = 500
MAX_SCROLL = 1200

def validate_action(plan: dict, screen_width: int, screen_height: int) -> tuple[bool, str]:
    action, args = plan.get("action"), plan.get("args", {})
    if action not in {"click", "double_click", "type", "hotkey", "scroll", "wait", "done"}:
        return False, "Unsupported action type; rejected by safety guard."
    if not isinstance(args, dict):
        return False, "Action args must be an object."
    if action == "done":
        return True, "No action required."
    if action in {"click", "double_click"}:
        try:
            x, y = int(args["x"]), int(args["y"])
        except (KeyError, TypeError, ValueError):
            return False, "Click requires integer x and y."
        if not (0 <= x < screen_width and 0 <= y < screen_height):
            return False, "Coordinates are outside the physical screen bounds."
    elif action == "type":
        value = args.get("text")
        if not isinstance(value, str) or not value or len(value) > MAX_TYPE_CHARS:
            return False, f"Type text must contain 1–{MAX_TYPE_CHARS} characters."
    elif action == "hotkey":
        keys = args.get("keys")
        if not isinstance(keys, list) or not keys or not all(isinstance(k, str) for k in keys):
            return False, "Hotkey requires a list of key names."
        normalized = tuple(sorted(k.lower() for k in keys))
        allowed = {tuple(sorted(x)) for x in SAFE_HOTKEYS}
        if normalized not in allowed:
            return False, "Hotkey is not on the explicit safe-shortcut allowlist."
    elif action == "scroll":
        amount = args.get("amount")
        if not isinstance(amount, int) or abs(amount) > MAX_SCROLL:
            return False, "Scroll amount must be an integer within ±1200."
        x, y = args.get("x"), args.get("y")
        if (x is None) != (y is None):
            return False, "Scroll coordinates must include both x and y."
        if x is not None:
            try:
                if not (0 <= int(x) < screen_width and 0 <= int(y) < screen_height):
                    return False, "Scroll position is outside screen bounds."
            except (TypeError, ValueError):
                return False, "Scroll coordinates must be integers."
    elif action == "wait":
        seconds = args.get("seconds", 1)
        if not isinstance(seconds, (int, float)) or not 0 <= seconds <= 10:
            return False, "Wait must be between 0 and 10 seconds."
    else:
        return False, "Unsupported action type; rejected by safety guard."
    return True, "Allowed."
