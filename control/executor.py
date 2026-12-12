"""Desktop actions. This module deliberately exposes no shell/process API."""
import time
import pyautogui
from pywinauto import Desktop  # optional Windows UIA library; coordinate prototype uses PyAutoGUI

pyautogui.FAILSAFE = True
pyautogui.PAUSE = 0.15

def execute(plan: dict) -> str:
    action, args = plan["action"], plan.get("args", {})
    if action == "click":
        pyautogui.click(int(args["x"]), int(args["y"]))
    elif action == "double_click":
        pyautogui.doubleClick(int(args["x"]), int(args["y"]))
    elif action == "type":
        pyautogui.write(args["text"], interval=0.02)
    elif action == "hotkey":
        pyautogui.hotkey(*[k.lower() for k in args["keys"]])
    elif action == "scroll":
        if args.get("x") is not None and args.get("y") is not None:
            pyautogui.moveTo(int(args["x"]), int(args["y"]))
        pyautogui.scroll(int(args["amount"]))
    elif action == "wait":
        time.sleep(float(args.get("seconds", 1)))
    elif action == "done":
        return "Planner selected done; nothing executed."
    return f"Executed: {action}"
