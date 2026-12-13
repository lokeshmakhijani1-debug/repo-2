"""Preview-only terminal assistant with checkpointed workflow controls."""
import json, logging, shlex, sys
from config import DEFAULT_DRY_RUN
from perception.screen import capture_screen, image_to_png_bytes
from perception.ocr import read_screen_text
from agent.planner import parse_plan
from control.guard import validate_action
from control.workflow import WorkflowEngine, WorkflowError
# Lazy Ollama symbols remain patchable for offline tests.
describe_screen = None
plan_action = None
class OllamaError(Exception): pass

workflow = WorkflowEngine()
class StatusPanel:
    def __init__(self, engine): self.engine=engine; self.stage="idle"; self.thinking=False
    def update(self, stage, thinking=False):
        self.stage=stage; self.thinking=thinking; s=self.engine.status()
        print(f"[STATUS] state={s['status']} stage={stage} ollama={'thinking/retrying' if thinking else 'idle'} step={s['step_index']}/{s['total_steps']} preview_only=true")
    def show(self):
        s=self.engine.status()
        print(f"[STATUS] state={s['status']} stage={s['active_stage']} step={s['step_index']}/{s['total_steps']} preview_only=true")
panel=StatusPanel(workflow)

def lifecycle(event, state): print(f"[WORKFLOW {event.upper()}] state={state['status']} step={state['index']}/{len(state['steps'])} preview-only")
workflow.notifier=lifecycle

def observe(user_prompt):
    image,w,h=capture_screen(); pw,ph=image.size; ocr=read_screen_text(image)
    summary=describe_screen(user_prompt,image_to_png_bytes(image),ocr)
    return summary,ocr,w,h,pw,ph

def map_preview_coordinates(plan, physical_width, physical_height, preview_width, preview_height):
    if plan["action"] in {"click","double_click","scroll"}:
        args=plan.setdefault("args",{})
        if "x" in args and "y" in args:
            args["x"]=round(int(args["x"])*physical_width/preview_width); args["y"]=round(int(args["y"])*physical_height/preview_height)

def preview_request(user_text):
    panel.update("screen capture + OCR")
    summary,ocr,w,h,pw,ph=observe(user_text)
    print("[SCREEN ANALYSIS] "+summary)
    panel.update("Ollama action planning",True)
    raw=plan_action(user_text,summary,ocr); plan=parse_plan(raw)
    panel.update("guard validation")
    map_preview_coordinates(plan,w,h,pw,ph)
    allowed,reason=validate_action(plan,w,h); print("[GUARD] "+reason)
    if not allowed: print("[BLOCKED] No action."); return {"allowed":False,"plan":plan}
    print("[PROPOSED ACTION] "+json.dumps(plan,ensure_ascii=False))
    print("[PREVIEW ONLY] Executor is not called; no OS input is sent.")
    panel.update("preview complete")
    return {"allowed":True,"plan":plan}

def _workflow_cli(tokens):
    import replay
    return replay.main(["workflow", "run", *tokens])

def main(argv=None):
    if argv is not None or len(sys.argv)>1:
        import replay
        return replay.main(list(argv if argv is not None else sys.argv[1:]))
    global describe_screen, plan_action, OllamaError
    from perception.ollama import describe_screen, plan_action, OllamaError
    _retry_logger=logging.getLogger('perception.ollama')
    _retry_logger.setLevel(logging.WARNING)
    if not any(getattr(h,'_repo2_status',False) for h in _retry_logger.handlers):
        h=logging.StreamHandler(); h._repo2_status=True; h.setFormatter(logging.Formatter('[OLLAMA RETRY] %(message)s')); _retry_logger.addHandler(h)
    print("Ollama Desktop Chat  PREVIEW ONLY (live desktop input disabled)")
    print("Commands: /help /screen /status /workflow run step1 | step2 /pause /resume /cancel /recover /quit")
    while True:
        try: text=input("\nYou> ").strip()
        except (EOFError,KeyboardInterrupt): print("\nExiting."); break
        if not text: continue
        if text in {"/quit", "quit"}: break
        if text.startswith("workflow run "):
            try: print(f"[WORKFLOW CLI] exit_code={_workflow_cli(shlex.split(text)[2:])}")
            except SystemExit as exc: print(f"[WORKFLOW CLI] exit_code={exc.code}")
            continue
        if text=="/help":
            print("/screen | /status | /workflow run <step> | <step> | /pause | /resume | /cancel | /recover | /quit"); continue
        if text=="/status": workflow.watchdog(); panel.show(); continue
        if text.startswith("/workflow run "):
            steps=[{"step_id":f"step-{i+1}","description":x.strip()} for i,x in enumerate(text[len("/workflow run "):].split("|")) if x.strip()]
            try: workflow.start(steps); panel.show(); workflow.run_preview()
            except WorkflowError as exc: print("[WORKFLOW ERROR] "+str(exc))
            continue
        if text=="/pause":
            try: workflow.pause()
            except WorkflowError as exc: print("[WORKFLOW ERROR] "+str(exc))
            continue
        if text=="/resume":
            try: workflow.resume(); workflow.run_preview()
            except WorkflowError as exc: print("[WORKFLOW ERROR] "+str(exc))
            continue
        if text=="/cancel":
            try: workflow.cancel()
            except WorkflowError as exc: print("[WORKFLOW ERROR] "+str(exc))
            continue
        if text=="/recover": panel.show(); print("[RECOVERY]",workflow.recover()["status"]); continue
        if text.startswith("/dry-run"):
            print("[SAFETY] Live execution is disabled; preview-only mode cannot be turned off."); continue
        try:
            workflow.watchdog()
            preview_request("Describe the current screen." if text=="/screen" else text)
        except OllamaError as exc: print(f"[OLLAMA ERROR] {exc}")
        except Exception as exc: print(f"[SAFE STOP] {type(exc).__name__}: {exc}")

if __name__=="__main__": raise SystemExit(main())
