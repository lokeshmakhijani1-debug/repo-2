import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, Mock
from requests import Timeout, ConnectionError, HTTPError
from control.workflow import WorkflowEngine, WorkflowError
from perception import ollama
import app
class Clock:
 def __init__(self): self.t=100
 def __call__(self): return self.t
class WorkflowTests(unittest.TestCase):
 def test_persist_idempotency_and_duplicate_ids(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"s.json"; e=WorkflowEngine(p); e.start([{"step_id":"a"},{"step_id":"b"}]); s=e.run_preview()
   self.assertEqual(s["status"],"completed"); self.assertEqual(len(s["completed_ids"]),2)
   self.assertTrue(all(x["preview_only"] for x in s["steps"]))
   self.assertEqual(WorkflowEngine(p).status()["completed_ids"],["a","b"])
   with self.assertRaises(WorkflowError): e.start([{"step_id":"x"},{"step_id":"x"}])
 def test_crash_recovery(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"s"; e=WorkflowEngine(p); e.start([{"step_id":"1"}])
   r=WorkflowEngine(p); self.assertEqual(r.status()["status"],"recovery_required"); self.assertEqual(r.recover()["status"],"paused")
 def test_pause_resume_cancel(self):
  with tempfile.TemporaryDirectory() as d:
   e=WorkflowEngine(Path(d)/"s"); e.start([{"step_id":"1"}]); self.assertEqual(e.pause()["status"],"paused")
   self.assertEqual(e.resume()["status"],"running"); self.assertEqual(e.cancel()["status"],"cancelled")
 def test_watchdog_notifications(self):
  with tempfile.TemporaryDirectory() as d:
   c=Clock(); events=[]; e=WorkflowEngine(Path(d)/"s",5,lambda x,s:events.append(x),c); e.start([{"step_id":"1"}]); c.t+=6
   self.assertTrue(e.watchdog()); self.assertEqual(e.status()["status"],"stalled"); self.assertEqual(events,["started","stalled"])
class OllamaTests(unittest.TestCase):
 @patch.object(ollama.time,"sleep")
 @patch.object(ollama.requests,"post")
 def test_bounded_retry_backoff(self,post,sleep):
  post.side_effect=[ConnectionError(),ConnectionError(),Mock(json=lambda:{"ok":1},raise_for_status=lambda:None)]
  with patch.object(ollama,"OLLAMA_MAX_RETRIES",2),patch.object(ollama,"OLLAMA_RETRY_BACKOFF_SECONDS",.1): self.assertEqual(ollama._post_with_retry("u",{},7,"m"),{"ok":1})
  self.assertEqual(post.call_count,3); self.assertEqual([x.args[0] for x in sleep.call_args_list],[.1,.2])
 @patch.object(ollama.requests,"post",side_effect=Timeout())
 def test_text_timeout(self,post):
  with patch.object(ollama,"OLLAMA_MAX_RETRIES",1),patch.object(ollama.time,"sleep"):
   with self.assertRaises(ollama.OllamaError): ollama._chat("m","p")
  self.assertEqual(post.call_count,2)
 @patch.object(ollama.requests,"post")
 def test_http_4xx_no_retry(self,post):
  post.return_value.raise_for_status.side_effect=HTTPError(response=Mock(status_code=400))
  with patch.object(ollama,"OLLAMA_MAX_RETRIES",3):
   with self.assertRaises(ollama.OllamaError): ollama._post_with_retry("u",{},1,"m")
  self.assertEqual(post.call_count,1)
 @patch.object(ollama.requests,"post",side_effect=ConnectionError())
 def test_connection_retries(self,post):
  with patch.object(ollama,"OLLAMA_MAX_RETRIES",2),patch.object(ollama.time,"sleep"):
   with self.assertRaises(ollama.OllamaError): ollama._post_with_retry("u",{},1,"m")
  self.assertEqual(post.call_count,3)
 @patch.object(ollama.requests,"post")
 def test_malformed_json(self,post):
  post.return_value.json.side_effect=ValueError("invalid"); post.return_value.raise_for_status.return_value=None
  with self.assertRaises(ollama.OllamaError): ollama._post_with_retry("u",{},1,"m")
  self.assertEqual(post.call_count,1)
 @patch.object(ollama,"_post_with_retry",return_value={})
 def test_empty_text(self,m):
  with self.assertRaises(ollama.OllamaError): ollama._chat("m","p")
 @patch.object(ollama,"_post_with_retry",return_value={"response":""})
 def test_empty_vision(self,m):
  with self.assertRaises(ollama.OllamaError): ollama._vision_generate("p",b"x")
 @patch.object(ollama.requests,"post",side_effect=Timeout())
 def test_vision_timeout(self,post):
  with patch.object(ollama,"OLLAMA_MAX_RETRIES",0):
   with self.assertRaises(ollama.OllamaError): ollama._vision_generate("p",b"x")
  self.assertEqual(post.call_count,1)
 @patch.object(ollama,"_post_with_retry",return_value={"response":"ok"})
 def test_vision_timeout_payload(self,m):
  with patch.object(ollama,"OLLAMA_VISION_TIMEOUT_SECONDS",17): self.assertEqual(ollama._vision_generate("p",b"x"),"ok")
  self.assertEqual(m.call_args.args[2],17); self.assertIn("images",m.call_args.args[1])
class AppTests(unittest.TestCase):
 @patch.object(app,"observe",return_value=("screen","ocr",100,100,100,100))
 @patch.object(app,"plan_action",return_value=json.dumps({"action":"click","args":{"x":10,"y":20},"reason":"test"}))
 @patch("control.executor.execute")
 def test_mocked_pipeline_preview_only(self,execute,plan,observe):
  r=app.preview_request("test"); self.assertTrue(r["allowed"]); execute.assert_not_called()
 @patch.object(app,"observe",return_value=("screen","ocr",100,100,100,100))
 @patch.object(app,"plan_action",return_value=json.dumps({"action":"shell","args":{},"reason":"bad"}))
 def test_unsafe_plan_blocked(self,plan,observe):
  with self.assertRaises(ValueError): app.preview_request("bad")
if __name__=="__main__": unittest.main()
