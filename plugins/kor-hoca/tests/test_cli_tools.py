import json, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
S=ROOT / "skills" / "kor-hoca" / "scripts"
class CliTests(unittest.TestCase):
    def test_doctor_reports_plugin_manifest(self):
        r=subprocess.run([sys.executable,str(S/"doctor.py")],capture_output=True,text=True)
        self.assertIn(r.returncode,(0,2),r.stderr)
        data=json.loads(r.stdout)
        self.assertTrue(any(x["name"]=="plugin_manifest" and x["ok"] for x in data["checks"]))
    def test_config_and_schema_are_valid_json(self):
        config=json.loads((ROOT / "skills" / "kor-hoca" / "kor-hoca.config.json").read_text())
        schema=json.loads((ROOT/"schemas"/"kor-hoca.config.schema.json").read_text())
        self.assertEqual(config["schema_version"],schema["properties"]["schema_version"]["const"])
    def test_contact_sheet_requires_render_files(self):
        with tempfile.TemporaryDirectory() as td:
            r=subprocess.run([sys.executable,str(S/"make_contact_sheet.py"),"--render-dir",td,"--output",str(Path(td)/"sheet.png")],capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0)
            self.assertIn("No ortho_",r.stderr+r.stdout)
if __name__=="__main__": unittest.main()
