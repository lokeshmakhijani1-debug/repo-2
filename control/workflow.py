"""Crash-safe preview-only workflow state machine."""
import json, os, tempfile, threading, time, uuid
from pathlib import Path
class WorkflowError(RuntimeError): pass
class WorkflowEngine:
    def __init__(self, checkpoint="workflow_checkpoint.json", stall_seconds=30, notifier=None, clock=time.time):
        self.path=Path(checkpoint); self.stall_seconds=stall_seconds; self.notifier=notifier or (lambda event,state:None); self.clock=clock; self.lock=threading.RLock(); self.state=self._load()
        if self.state.get("status")=="running":
            self.state.update(status="recovery_required",error="Interrupted during a running step; manual review required."); self._save(); self._notify("stalled")
    def _default(self): return {"run_id":None,"status":"idle","steps":[],"index":0,"completed_ids":[],"active_stage":"idle","updated_at":self.clock(),"error":None}
    def _load(self):
        if not self.path.exists(): return self._default()
        try:
            d=json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(d,dict) or not isinstance(d.get("steps",[]),list): raise ValueError()
            s=self._default(); s.update(d); return s
        except (OSError,ValueError,TypeError): return self._default()
    def _save(self):
        self.state["updated_at"]=self.clock(); self.path.parent.mkdir(parents=True,exist_ok=True); fd,tmp=tempfile.mkstemp(prefix=self.path.name,dir=str(self.path.parent))
        try:
            with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(self.state,f,indent=2); f.flush(); os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
    def _notify(self,e): self.notifier(e,dict(self.state))
    def start(self,steps):
        with self.lock:
            if self.state["status"] in {"running","paused"}: raise WorkflowError("Workflow already active.")
            out=[]
            for i,x in enumerate(steps):
                sid=str(x.get("step_id") or uuid.uuid4())
                if any(y["step_id"]==sid for y in out): raise WorkflowError("Duplicate step_id.")
                out.append({"step_id":sid,"description":str(x.get("description",f"Step {i+1}")),"status":"pending"})
            if not out: raise WorkflowError("Workflow requires steps.")
            self.state.update(run_id=str(uuid.uuid4()),status="running",steps=out,index=0,completed_ids=[],active_stage="preview",error=None); self._save(); self._notify("started"); return self.status()
    def run_preview(self):
        with self.lock:
            if self.state["status"]!="running": return self.status()
            while self.state["index"]<len(self.state["steps"]):
                x=self.state["steps"][self.state["index"]]; sid=x["step_id"]
                if sid not in self.state["completed_ids"]:
                    x.update(status="previewed",preview_only=True); self.state["completed_ids"].append(sid); self._save()
                self.state["index"]+=1
            self.state.update(status="completed",active_stage="completed"); self._save(); self._notify("completed"); return self.status()
    def pause(self):
        with self.lock:
            if self.state["status"]!="running": raise WorkflowError("Only running workflows can pause.")
            self.state.update(status="paused",active_stage="paused"); self._save(); self._notify("paused"); return self.status()
    def resume(self):
        with self.lock:
            if self.state["status"]!="paused": raise WorkflowError("Only paused workflows can resume.")
            self.state.update(status="running",active_stage="preview"); self._save(); self._notify("resumed"); return self.status()
    def cancel(self):
        with self.lock:
            if self.state["status"] not in {"running","paused","recovery_required","stalled"}: raise WorkflowError("No cancellable workflow.")
            self.state.update(status="cancelled",active_stage="cancelled"); self._save(); self._notify("cancelled"); return self.status()
    def recover(self):
        with self.lock:
            if self.state["status"]=="recovery_required": self.state.update(status="paused",active_stage="recovered_review"); self._save()
            return self.status()
    def watchdog(self):
        with self.lock:
            stalled=self.state["status"]=="running" and self.clock()-self.state["updated_at"]>self.stall_seconds
            if stalled: self.state.update(status="stalled",active_stage="stalled"); self._save(); self._notify("stalled")
            return stalled
    def status(self):
        s=dict(self.state); s.update(total_steps=len(s["steps"]),step_index=self.state["index"],preview_only=True); return s
