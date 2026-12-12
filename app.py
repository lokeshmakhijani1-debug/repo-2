"""Terminal chat loop: observe -> plan -> validate -> preview -> confirm -> execute."""
import json
from config import DEFAULT_DRY_RUN, CONFIRM_EVERY_ACTION
from perception.screen import capture_screen, image_to_png_bytes
from perception.ocr import read_screen_text
from perception.ollama import describe_screen, plan_action, OllamaError
from agent.planner import parse_plan
from control.guard import validate_action
from control.executor import execute

def observe(user_prompt: str):
    image, physical_width, physical_height = capture_screen()
    preview_width, preview_height = image.size
    ocr = read_screen_text(image)
    summary = describe_screen(user_prompt, image_to_png_bytes(image), ocr)
    return summary, ocr, physical_width, physical_height, preview_width, preview_height

def map_preview_coordinates(plan: dict, physical_width: int, physical_height: int,
                            preview_width: int, preview_height: int) -> None:
    """Convert model-visible resized screenshot coordinates to physical desktop pixels."""
    if plan["action"] in {"click", "double_click", "scroll"}:
        args = plan.setdefault("args", {})
        if "x" in args and "y" in args:
            args["x"] = round(int(args["x"]) * physical_width / preview_width)
            args["y"] = round(int(args["y"]) * physical_height / preview_height)

def main():
    dry_run = DEFAULT_DRY_RUN
    print("Ollama Desktop Chat — local-only prototype")
    print(f"Dry-run: {'ON (actions will not execute)' if dry_run else 'OFF (confirmation still required)'}")
    print("Type /help for commands. Move mouse to top-left corner for PyAutoGUI failsafe.")
    while True:
        try:
            user_text = input("\nYou> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not user_text:
            continue
        if user_text == "/quit":
            break
        if user_text == "/help":
            print("/screen | /dry-run on|off | /help | /quit")
            continue
        if user_text.startswith("/dry-run "):
            value = user_text.split(maxsplit=1)[1].lower()
            if value not in {"on", "off"}:
                print("Use /dry-run on or /dry-run off.")
            else:
                dry_run = value == "on"
                print(f"[SAFETY] Dry-run is now {'ON' if dry_run else 'OFF'}.")
            continue
        request = "Describe the current screen." if user_text == "/screen" else user_text
        try:
            print("[1/4] Capturing screen and reading OCR...")
            summary, ocr, width, height, preview_w, preview_h = observe(request)
            print("\n[SCREEN ANALYSIS]\n" + summary)
            print("\n[2/4] Asking Ollama for one proposed action...")
            raw = plan_action(request, summary, ocr)
            plan = parse_plan(raw)
            print("[PLANNER RAW] " + raw[:1800])
            map_preview_coordinates(plan, width, height, preview_w, preview_h)
            print("[3/4] Validating action...")
            allowed, reason = validate_action(plan, width, height)
            print(f"[GUARD] {reason}")
            if not allowed:
                print("[BLOCKED] Nothing executed.")
                continue
            print("[PROPOSED ACTION] " + json.dumps(plan, ensure_ascii=False))
            if plan["action"] == "done":
                print("[DONE] No action needed.")
                continue
            if dry_run:
                print("[DRY-RUN] Preview only. No input was sent to Windows.")
                continue
            if CONFIRM_EVERY_ACTION:
                answer = input("Execute this action? Type 'yes' to confirm: ").strip().lower()
                if answer != "yes":
                    print("[CANCELLED] No action executed.")
                    continue
            print("[4/4] Executing...")
            print("[RESULT] " + execute(plan))
        except OllamaError as exc:
            print(f"[OLLAMA ERROR] {exc}")
        except Exception as exc:
            print(f"[ERROR] {type(exc).__name__}: {exc}")
            print("[SAFE STOP] No further action taken for this turn.")

if __name__ == "__main__":
    main()
