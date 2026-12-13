import json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import replay
class ReplayTests(unittest.TestCase):
 def test_normalized_preview(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/"w.json";p.write_text(json.dumps({"schema_version":1,"coordinate_space":"normalized_0_to_1","steps":[{"action":"click","x":.5,"y":.25}]}))
   r=replay.preview_workflow(p,(1920,1080))
  self.assertEqual(r["executed"],0);self.assertEqual(r["screen_size"],[1920,1080])
 def test_bad_coordinates(self):
  with self.assertRaises(replay.WorkflowValidationError):replay.validate_workflow({"schema_version":1,"coordinate_space":"normalized_0_to_1","steps":[{"action":"click","x":999,"y":2}]})
 def test_live_refused(self):
  with patch("pynput.mouse.Controller") as m,patch("pynput.keyboard.Controller") as k:
   with self.assertRaises(replay.LiveExecutionDisabled):replay.run_workflow("unused",dry_run=False)
   m.assert_not_called();k.assert_not_called()
 def test_sample_12(self):
  p=Path(__file__).parents[1]/"workflows"/"sample_12_step.json"
  self.assertEqual(len(replay.validate_workflow(json.loads(p.read_text(encoding="utf-8")))),12)
if __name__=="__main__":unittest.main()
