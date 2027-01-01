import json, subprocess, sys, tempfile, unittest
from pathlib import Path
import cv2
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
S=ROOT / "skills" / "kor-hoca" / "scripts"

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.base=Path(self.tmp.name)
        self.render=self.base/"render"; self.refs=self.base/"refs"; self.render.mkdir(); self.refs.mkdir()
        front=np.full((160,160,3),245,np.uint8)
        cv2.rectangle(front,(50,70),(110,135),(20,20,20),-1)
        cv2.fillPoly(front,[np.array([[42,73],[80,25],[118,73]],np.int32)],(20,20,20))
        side=np.full((160,160,3),245,np.uint8); cv2.rectangle(side,(55,40),(105,135),(20,20,20),-1)
        cv2.imwrite(str(self.refs/"front.png"),front); cv2.imwrite(str(self.refs/"side.png"),side)
        for fname,which in (("ortho_az000_el00.png","front"),("ortho_az090_el00.png","side")):
            rgba=np.zeros((160,160,4),np.uint8)
            if which=="front":
                cv2.rectangle(rgba,(50,70),(110,135),(180,180,180,255),-1)
                cv2.fillPoly(rgba,[np.array([[42,73],[80,25],[118,73]],np.int32)],(180,180,180,255))
            else: cv2.rectangle(rgba,(55,40),(105,135),(180,180,180,255),-1)
            cv2.imwrite(str(self.render/fname),rgba)
        meta={"candidates":[{"file":"ortho_az000_el00.png","projection":"ORTHO","azimuth_deg":0,"elevation_deg":0},{"file":"ortho_az090_el00.png","projection":"ORTHO","azimuth_deg":90,"elevation_deg":0}]}
        (self.render/"views.json").write_text(json.dumps(meta),encoding="utf-8")
    def tearDown(self): self.tmp.cleanup()
    def test_multiview_report_written(self):
        out=self.base/"multi"
        r=subprocess.run([sys.executable,str(S/"compare_multiview.py"),"--render-dir",str(self.render),"--output-dir",str(out),"--view",f"front={self.refs/'front.png'}","--view",f"side={self.refs/'side.png'}"],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        data=json.loads((out/"multiview_report.json").read_text())
        self.assertEqual(data["view_count"],2)
        self.assertGreater(data["aggregate_similarity_score"],90)
    def test_html_report_embeds_visuals(self):
        analysis=self.base/"analysis"
        r=subprocess.run([sys.executable,str(S/"compare_views.py"),"--reference",str(self.refs/"front.png"),"--render-dir",str(self.render),"--output-dir",str(analysis)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        report_data=json.loads((analysis/"report.json").read_text())
        self.assertEqual(len(report_data.get("reference_sha256","")),64)
        self.assertEqual(len(report_data.get("selected_render_sha256","")),64)
        html_path=analysis/"index.html"
        r=subprocess.run([sys.executable,str(S/"build_html_report.py"),"--report",str(analysis/"report.json"),"--output",str(html_path)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        self.assertIn("data:image/png;base64,",html_path.read_text())
    def test_revision_guard_detects_drop(self):
        old=self.base/"old.json"; new=self.base/"new.json"
        old.write_text(json.dumps({"round":"r1","best_metrics":{"similarity_score":90,"iou":.9,"dice":.9,"contour_f1":.9}}))
        new.write_text(json.dumps({"round":"r2","best_metrics":{"similarity_score":85,"iou":.8,"dice":.8,"contour_f1":.8}}))
        r=subprocess.run([sys.executable,str(S/"revision_guard.py"),"--previous",str(old),"--current",str(new),"--threshold","2"],capture_output=True,text=True)
        self.assertEqual(r.returncode,3)
        self.assertTrue(json.loads(r.stdout)["regression"])

if __name__=="__main__": unittest.main()
