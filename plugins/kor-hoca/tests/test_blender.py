"""GLB/GLTF input validation, plus real Blender integration tests.

Integration tests need one of:
  KOR_HOCA_BLENDER=/path/to/blender
  KOR_HOCA_BPY_PYTHON=/path/to/python-with-bpy
Without them they are reported as SKIPPED, never as passed.
"""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "skills" / "kor-hoca" / "scripts"
BLENDER = os.environ.get("KOR_HOCA_BLENDER") or shutil.which("blender")
BPY = os.environ.get("KOR_HOCA_BPY_PYTHON")

MAKE_ASSET = '''
import bpy, sys
out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=2)
bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=1.5, depth=1.2, location=(0, 0, 1.6))
bpy.ops.export_scene.gltf(filepath=out, export_format="GLB" if out.endswith(".glb") else "GLTF_SEPARATE")
'''


# The bpy wheel can segfault while the interpreter shuts down, after the script has finished.
# os._exit skips that teardown; the script's own exit code is preserved.
BPY_RUNNER = '''
import os, runpy, sys, traceback
script, code = sys.argv[1], 0
sys.argv = sys.argv[1:]
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit as exc:
    code = exc.code or 0
except BaseException:
    traceback.print_exc()
    code = 1
sys.stdout.flush(); sys.stderr.flush()
os._exit(code)
'''


def blender(script, *args):
    if BPY:
        cmd = [BPY, "-c", BPY_RUNNER, str(script), "--", *map(str, args)]
    else:
        cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script), "--", *map(str, args)]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=240)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class InputValidationTests(unittest.TestCase):
    def test_unsupported_or_missing_input_is_rejected(self):
        sys.path.insert(0, str(S))
        from blender_input import check_input
        with tempfile.TemporaryDirectory() as td:
            obj = Path(td) / "a.obj"
            obj.write_text("v 0 0 0")
            with self.assertRaisesRegex(ValueError, r"\.glb"):
                check_input(obj)
            with self.assertRaisesRegex(ValueError, "not found"):
                check_input(Path(td) / "missing.glb")
            ok = Path(td) / "A.GLB"
            ok.write_bytes(b"x")
            self.assertEqual(check_input(ok), ok.resolve())


@unittest.skipUnless(BLENDER or BPY, "Blender not available: integration NOT tested")
class BlenderIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.base = Path(cls.tmp.name)
        maker = cls.base / "make.py"
        maker.write_text(MAKE_ASSET)
        cls.glb = cls.base / "house.glb"
        p = blender(maker, cls.glb)
        assert cls.glb.is_file(), p.stdout[-2000:] + p.stderr[-2000:]
        cls.before = sha(cls.glb)
        cls.render = cls.base / "render"
        cls.capture = blender(S / "capture_views.py", "--input", cls.glb, "--output-dir", cls.render,
                              "--resolution", 256, "--azimuth-steps", 8, "--elevations", "0,20")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def meta(self):
        self.assertEqual(self.capture.returncode, 0, self.capture.stdout[-2000:] + self.capture.stderr[-2000:])
        return json.loads((self.render / "views.json").read_text())

    def test_capture_writes_unclipped_pngs_and_metadata(self):
        meta = self.meta()
        self.assertEqual(len(meta["candidates"]), 32)
        self.assertEqual(meta["renderer"]["engine"], "CYCLES")
        self.assertEqual(meta["resolution"], 256)
        self.assertEqual(meta["source"]["format"], "glb")
        self.assertEqual(meta["source"]["sha256"], self.before)
        self.assertIn("import_settings", meta["source"])
        self.assertIn("ortho_scale", meta["camera"])
        self.assertTrue(meta["blender_version"])
        self.assertEqual(sha(self.glb), self.before, "source file was modified")
        for row in meta["candidates"]:
            image = cv2.imread(str(self.render / row["file"]), cv2.IMREAD_UNCHANGED)
            a = image[:, :, 3]
            self.assertGreater(image[:, :, :3][a > 250].mean(), 50, f"too dark to inspect: {row['file']}")
            self.assertGreater(np.count_nonzero(a), 500, row["file"])
            self.assertFalse(a[0].any() or a[-1].any() or a[:, 0].any() or a[:, -1].any(), f"clipped: {row['file']}")

    def test_mesh_audit_reads_glb(self):
        out = self.base / "audit.json"
        p = blender(S / "mesh_audit.py", "--input", self.glb, "--output", out)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        data = json.loads(out.read_text())
        self.assertEqual(data["object_count"], 2)
        self.assertGreater(data["totals"]["triangles"], 0)
        self.assertEqual(data["source"]["format"], "glb")

    def test_render_to_report_positive_and_negative_control(self):
        self.meta()
        tower = self.base / "tower.png"
        img = np.zeros((256, 256, 4), np.uint8)
        img[20:236, 118:138] = 255
        cv2.imwrite(str(tower), img)
        for name, ref, green in (("pos", self.render / "ortho_az000_el00.png", True), ("neg", tower, False)):
            out = self.base / name
            p = subprocess.run([sys.executable, str(S / "compare_views.py"), "--reference", str(ref),
                                "--render-dir", str(self.render), "--output-dir", str(out)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stderr)
            r = json.loads((out / "report.json").read_text())
            self.assertEqual(r["decision"] == "GREEN", green, r["warnings"])
            self.assertEqual(r["render_info"]["renderer"]["engine"], "CYCLES")

    def test_gltf_separate_is_supported(self):
        maker, gltf, out = self.base / "make.py", self.base / "sep.gltf", self.base / "audit2.json"
        blender(maker, gltf)
        p = blender(S / "mesh_audit.py", "--input", gltf, "--output", out)
        self.assertEqual(p.returncode, 0, p.stderr[-2000:])

    @unittest.skipIf(BPY or not BLENDER, "needs the Blender CLI to open a .blend")
    def test_blend_file_flow_keeps_file_unchanged(self):
        maker, scene = self.base / "blend.py", self.base / "s.blend"
        maker.write_text("import bpy,sys\nbpy.ops.wm.read_factory_settings(use_empty=True)\n"
                         "bpy.ops.mesh.primitive_cube_add()\n"
                         "bpy.ops.wm.save_as_mainfile(filepath=sys.argv[-1])\n")
        blender(maker, scene)
        before, out = sha(scene), self.base / "blendcap"
        p = subprocess.run([BLENDER, "-b", str(scene), "--python-exit-code", "1", "--python",
                            str(S / "capture_views.py"), "--", "--output-dir", str(out), "--engine", "CYCLES",
                            "--resolution", "256", "--azimuth-steps", "4", "--elevations", "0"],
                           capture_output=True, text=True, timeout=240)
        self.assertEqual(p.returncode, 0, p.stdout[-2000:] + p.stderr[-2000:])
        meta = json.loads((out / "views.json").read_text())
        self.assertEqual(meta["source"]["format"], "blend")
        self.assertEqual(meta["renderer"]["engine"], "CYCLES")
        self.assertEqual(sha(scene), before)

    def test_unsupported_extension_fails_early(self):
        bad = self.base / "a.obj"
        bad.write_text("v 0 0 0")
        p = blender(S / "capture_views.py", "--input", bad, "--output-dir", self.base / "no")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("KOR_HOCA_ERROR", p.stdout + p.stderr)
        self.assertFalse((self.base / "no").exists())


if __name__ == "__main__":
    unittest.main()
