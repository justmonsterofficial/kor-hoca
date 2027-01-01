"""Edge cases found while preparing the 3.1.1 release; all run the real CLIs."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "kor-hoca" / "scripts"


def write(path, image):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(cv2.imencode(".png", image)[1].tobytes())


def subject():
    image = np.zeros((400, 400, 4), np.uint8)
    cv2.rectangle(image, (100, 80), (300, 320), (90, 90, 90, 255), -1)
    return image


class RobustnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        write(self.root / "ref.png", subject())
        write(self.root / "renders" / "ortho_az000_el00.png", subject())

    def tearDown(self):
        self.temp.cleanup()

    def run_cli(self, script, *args, **env):
        return subprocess.run([sys.executable, str(SCRIPTS / script), *args], cwd=self.root,
                              capture_output=True, encoding="utf-8", errors="replace",
                              env={**os.environ, **env})

    def single(self, reference="ref.png", out="out", *extra, **env):
        return self.run_cli("compare_views.py", "--reference", reference, "--render-dir", "renders",
                            "--output-dir", out, *extra, **env)

    def test_16_bit_png_reference(self):
        gray = np.full((400, 400), 65535, np.uint16)
        gray[80:320, 100:300] = 10000
        write(self.root / "ref16.png", gray)
        result = self.single("ref16.png")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_non_ascii_paths_on_legacy_console(self):
        write(self.root / "ş ğ ı" / "ref.png", subject())
        result = self.single("ş ğ ı/ref.png", "ş ğ ı/out", PYTHONIOENCODING="cp1252")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "ş ğ ı" / "out" / "best_overlay.png").is_file())

    def test_malformed_or_unsafe_view_name_is_a_clean_error(self):
        for view in ("frontref.png", "../../escape=ref.png", "=ref.png"):
            result = self.run_cli("compare_multiview.py", "--render-dir", "renders",
                                  "--output-dir", "mv/a", "--view", view)
            self.assertEqual(result.returncode, 2, view)
            self.assertIn("KOR_HOCA_ERROR", result.stderr)
            self.assertNotIn("Traceback", result.stderr)
        self.assertFalse((self.root / "escape").exists())

    def test_misspelled_threshold_is_rejected(self):
        (self.root / "c.json").write_text('{"decision":{"warn":{"iou_minn":0.9}}}', encoding="utf-8")
        result = self.single("ref.png", "out", "--config", "c.json")
        self.assertEqual(result.returncode, 2)
        self.assertIn("iou_minn", result.stderr)

    def test_stale_renders_not_listed_in_views_json_are_ignored(self):
        other = np.zeros((400, 400, 4), np.uint8)
        cv2.circle(other, (200, 200), 100, (90, 90, 90, 255), -1)
        write(self.root / "renders" / "ortho_az000_el00.png", other)
        write(self.root / "renders" / "persp_az090_el00.png", subject())  # left over
        meta = {"candidates": [{"file": "ortho_az000_el00.png", "projection": "ORTHO"}]}
        (self.root / "renders" / "views.json").write_text(json.dumps(meta), encoding="utf-8")
        result = self.single()
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.root / "out" / "report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["selected_render_name"], "ortho_az000_el00.png")
        self.assertEqual(report["candidate_count"], 1)


if __name__ == "__main__":
    unittest.main()
