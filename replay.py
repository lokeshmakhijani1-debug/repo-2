"""Fail-closed JSON workflow preview CLI; never sends desktop input."""
import argparse,json,math,sys
from pathlib import Path
ACTIONS={"open_app","focus_window","wait","mouse_move","click","type_text","shortcut","key_press","ocr_check"}
SPECIAL={"win","cmd","ctrl","shift","alt","enter","esc","tab","space","backspace","delete","up","down","left","right","home","end","pageup","pagedown"}
MODS={"ctrl","alt","shift","win"}
class WorkflowValidationError(ValueError):pass
class LiveExecutionDisabled(RuntimeError):pass
def unit(v):return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=1
def validate_workflow(d):
 if not isinstance(d,dict) or d.get("schema_version")!=1 or d.get("coordinate_space")!="normalized_0_to_1":raise WorkflowValidationError("Expected schema_version=1 and normalized_0_to_1 coordinates.")
 ss=d.get("steps")
 if not isinstance(ss,list) or not 1<=len(ss)<=1000:raise WorkflowValidationError("steps must contain 1..1000 entries.")
 for i,s in enumerate(ss,1):
  if not isinstance(s,dict) or s.get("action") not in ACTIONS:raise WorkflowValidationError(f"Step {i}: unsupported action.")
  a=s["action"]
  if a in {"click","mouse_move"} and (not unit(s.get("x")) or not unit(s.get("y"))):raise WorkflowValidationError(f"Step {i}: x/y must be normalized 0..1.")
  if a=="click" and s.get("button","left") not in {"left","middle","right"}:raise WorkflowValidationError(f"Step {i}: invalid button.")
  if a=="wait" and (type(s.get("duration_ms",0)) is not int or not 0<=s.get("duration_ms",0)<=120000):raise WorkflowValidationError(f"Step {i}: invalid wait.")
  if a=="type_text" and (not isinstance(s.get("text"),str) or not 1<=len(s["text"])<=10000 or s.get("text_opt_in") is not True):raise WorkflowValidationError(f"Step {i}: text requires text_opt_in=true.")
  if a=="shortcut":
   k=[str(x).lower() for x in s.get("keys",[])] if isinstance(s.get("keys"),list) else []
   if not 2<=len(k)<=4 or any(x not in MODS for x in k[:-1]) or k[-1] in MODS or not(k[-1] in SPECIAL or len(k[-1])==1):raise WorkflowValidationError(f"Step {i}: invalid shortcut.")
  if a=="key_press" and str(s.get("key","")).lower() not in SPECIAL and not(len(str(s.get("key","")))==1 and s.get("text_opt_in") is True):raise WorkflowValidationError(f"Step {i}: unsupported key.")
  if a in {"open_app","focus_window"} and not(s.get("app") or s.get("title")):raise WorkflowValidationError(f"Step {i}: app/title required.")
  if a=="ocr_check" and not(isinstance(s.get("expected"),str) and s["expected"].strip()):raise WorkflowValidationError(f"Step {i}: expected OCR text required.")
 return ss
def get_size(spec=None):
 if spec:
  try:w,h=(int(v) for v in spec.lower().split("x",1))
  except Exception:raise WorkflowValidationError("--screen-size must be WIDTHxHEIGHT.")
  if not 1<=w<=32768 or not 1<=h<=32768:raise WorkflowValidationError("screen size out of range.")
  return w,h
 try:
  import pyautogui
  z=pyautogui.size();return int(z.width),int(z.height)
 except Exception:return 1920,1080
def preview_workflow(path,size=None):
 p=Path(path).expanduser().resolve();d=json.loads(p.read_text(encoding="utf-8"));ss=validate_workflow(d);w,h=size or get_size()
 print(f"[WORKFLOW] {d.get('workflow_name',p.stem)} | {len(ss)} steps")
 print(f"[MODE] PREVIEW ONLY | normalized_0_to_1 | screen={w}x{h}")
 print("[DPI] Normalized coordinates map to current desktop dimensions; no fixed pixels.")
 for i,s in enumerate(ss,1):
  a=s["action"];desc=s.get("description",a)
  if a in {"click","mouse_move"}:print(f"[STEP {i:02d}/{len(ss):02d}] {desc} | {a} -> ({round(s['x']*(w-1))}, {round(s['y']*(h-1))}) px")
  elif a=="ocr_check":print(f"[STEP {i:02d}/{len(ss):02d}] {desc} | OCR adapter required; preview only")
  else:print(f"[STEP {i:02d}/{len(ss):02d}] {desc} | {a}")
 print(f"[RESULT] {len(ss)} steps validated; 0 desktop actions executed.")
 return {"status":"previewed","steps":len(ss),"executed":0,"screen_size":[w,h],"preview_only":True}
def run_workflow(path,*,dry_run=True,screen=None):
 if not dry_run:raise LiveExecutionDisabled("Live desktop execution disabled; use --dry-run.")
 return preview_workflow(path,screen)
def main(argv=None):
 p=argparse.ArgumentParser();c=p.add_subparsers(dest="cmd",required=True);w=c.add_parser("workflow");q=w.add_subparsers(dest="sub",required=True);r=q.add_parser("run")
 r.add_argument("--file",required=True);g=r.add_mutually_exclusive_group();g.add_argument("--dry-run",action="store_true");g.add_argument("--live",action="store_true");r.add_argument("--screen-size")
 a=p.parse_args(argv)
 if a.live:print("[BLOCKED] Live desktop execution disabled; no input sent.",file=sys.stderr);return 3
 try:run_workflow(a.file,screen=get_size(a.screen_size) if a.screen_size else None);return 0
 except (WorkflowValidationError,json.JSONDecodeError,FileNotFoundError,OSError) as e:print(f"[INVALID WORKFLOW] {e}",file=sys.stderr);return 2
 except Exception as e:print(f"[REPLAY ERROR] {type(e).__name__}: {e}",file=sys.stderr);return 4
if __name__=="__main__":raise SystemExit(main())
