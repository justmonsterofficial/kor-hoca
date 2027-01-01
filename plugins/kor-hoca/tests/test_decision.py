"""P0 regression tests. They drive the real CLI, not only compare_masks()."""
import json, subprocess, sys, tempfile, unittest
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S = ROOT / "skills" / "kor-hoca" / "scripts"
GRAY = (180, 180, 180, 255)


def poly(points, size=(512, 512)):
    m = np.zeros(size, np.uint8)
    cv2.fillPoly(m, [np.array(points, np.int32)], 255)
    return m


def house(dx=0, dy=0, scale=1.0, size=(512, 512)):
    pts = (np.array([[160, 400], [160, 230], [256, 110], [352, 230], [352, 400]]) - 256) * scale + 256
    return poly(pts + [dx, dy], size)


def comb():
    """Castle-like crenellated outline."""
    top = [[x, 140 if i % 2 == 0 else 250] for i, x in enumerate(np.repeat(range(110, 411, 30), 2)[1:-1])]
    return poly([[110, 400]] + top + [[410, 400]])


def blob():
    """City-centre-like outline with roughly the same area but another contour."""
    return poly([[110, 400], [140, 250], [230, 120], [300, 210], [350, 150], [410, 300], [410, 400]])


def save_ref(path, mask):
    img = np.full(mask.shape + (3,), 245, np.uint8)
    img[mask > 0] = 20
    cv2.imwrite(str(path), img)


def save_render(path, mask):
    rgba = np.zeros(mask.shape + (4,), np.uint8)
    rgba[mask > 0] = GRAY
    cv2.imwrite(str(path), rgba)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.n = 0

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, ref, renders, extra=(), metadata=True):
        """renders: list of masks. Returns (process, report or None, outdir)."""
        self.n += 1
        d = self.base / f"case{self.n}"
        rd, out = d / "render", d / "out"
        rd.mkdir(parents=True)
        if isinstance(ref, Path):
            ref_path = ref
        else:
            ref_path = d / "ref.png"
            save_ref(ref_path, ref)
        rows = []
        for i, mask in enumerate(renders):
            name = f"ortho_az{i * 45:03d}_el00.png"
            save_render(rd / name, mask)
            rows.append({"file": name, "projection": "ORTHO", "azimuth_deg": i * 45, "elevation_deg": 0})
        if metadata:
            (rd / "views.json").write_text(json.dumps({"candidates": rows}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(S / "compare_views.py"), "--reference", str(ref_path),
                            "--render-dir", str(rd), "--output-dir", str(out), *extra],
                           capture_output=True, text=True)
        rp = out / "report.json"
        report = json.loads(rp.read_text(encoding="utf-8")) if rp.exists() else None
        return p, report, out

    def ok(self, *a, **k):
        p, report, out = self.run_cli(*a, **k)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return report, out


class MetricFamilyTests(Base):
    def test_same_shape_same_frame_is_green(self):
        r, _ = self.ok(house(), [house()])
        self.assertEqual(r["schema_version"], 3)
        self.assertGreater(r["shape_metrics"]["shape_similarity_score"], 98)
        self.assertAlmostEqual(r["frame_metrics"]["frame_scale_ratio"], 1.0, delta=0.02)
        self.assertLess(r["frame_metrics"]["frame_centroid_distance"], 0.01)
        self.assertEqual(r["decision"], "GREEN", r["warnings"])
        self.assertEqual(r["blocking_reasons"], [])
        self.assertIn(r["confidence"], ("high", "medium"))

    def test_scale_change_visible_only_in_frame_metrics(self):
        r, _ = self.ok(house(), [house(scale=0.6)])
        self.assertGreater(r["shape_metrics"]["shape_iou"], 0.95)
        self.assertAlmostEqual(r["frame_metrics"]["frame_scale_ratio"], 0.6, delta=0.03)
        self.assertEqual(r["frame_metrics"]["mode"], "diagnostic")
        self.assertNotEqual(r["decision"], "RED")

    def test_position_change_visible_only_in_frame_metrics(self):
        r, _ = self.ok(house(), [house(dx=100)])
        self.assertGreater(r["shape_metrics"]["shape_iou"], 0.95)
        self.assertAlmostEqual(r["frame_metrics"]["frame_centroid_distance"], 100 / 512, delta=0.02)
        self.assertNotEqual(r["decision"], "RED")

    def test_declared_same_framing_blocks_green_but_not_red(self):
        r, _ = self.ok(house(), [house(dx=100)], extra=["--same-framing"])
        self.assertEqual(r["frame_metrics"]["mode"], "evaluated")
        self.assertEqual(r["decision"], "AMBER")
        self.assertTrue(any(t["metric"].startswith("frame_") for t in r["thresholds_triggered"]))

    def test_resolution_and_aspect_ratio_are_consistent(self):
        # Same subject, reference canvas padded to 2:1 and then doubled.
        wide = np.zeros((512, 1024), np.uint8)
        wide[:, 256:768] = house()
        big = cv2.resize(wide, (2048, 1024), interpolation=cv2.INTER_NEAREST)
        a, _ = self.ok(wide, [house()])
        b, _ = self.ok(big, [house()])
        for r in (a, b):
            self.assertGreater(r["shape_metrics"]["shape_iou"], 0.98)
        for key in ("frame_scale_ratio", "frame_centroid_distance"):
            self.assertAlmostEqual(a["frame_metrics"][key], b["frame_metrics"][key], delta=0.01)
        # Frames are padded to a square, never stretched: a 2:1 frame halves the subject.
        self.assertAlmostEqual(a["frame_metrics"]["frame_scale_ratio"], 2.0, delta=0.05)


class NegativeTests(Base):
    def test_contour_mismatch_is_flagged_strongly(self):
        r, out = self.ok(comb(), [blob()] * 8)
        self.assertGreater(r["shape_metrics"]["shape_iou"], 0.55)
        metrics = {t["metric"] for t in r["thresholds_triggered"]}
        self.assertIn("shape_contour_f1", metrics)
        self.assertIn("shape_chamfer_px", metrics)
        self.assertNotEqual(r["decision"], "GREEN")
        self.assertTrue(any("KRİTİK" in w and "Kontur F1" in w for w in r["warnings"]), r["warnings"])
        md = (out / "summary.md").read_text(encoding="utf-8")
        self.assertLess(md.index("KRİTİK"), md.index("## Şekil metrikleri"))

    def test_composite_is_not_inflated_by_area_overlap(self):
        r, _ = self.ok(comb(), [blob()])
        m = r["best_metrics"]
        self.assertLess(m["similarity_score"], m["legacy_similarity_score"] - 5)

    def test_unrelated_assets_with_full_coverage_are_red(self):
        tall = poly([[236, 60], [276, 60], [276, 450], [236, 450]])
        r, _ = self.ok(comb(), [tall] * 8)
        self.assertEqual(r["decision"], "RED", r["warnings"])
        self.assertTrue(r["blocking_reasons"])

    def test_poor_camera_coverage_downgrades_red_to_amber(self):
        tall = poly([[236, 60], [276, 60], [276, 450], [236, 450]])
        r, _ = self.ok(comb(), [tall] * 4)
        self.assertEqual(r["decision"], "AMBER")
        self.assertTrue(r["blocking_reasons"])

    def test_unknown_projection_cannot_be_green(self):
        r, _ = self.ok(house(), [house()], metadata=False)
        self.assertEqual(r["selected_projection"], "unknown")
        self.assertEqual(r["decision"], "AMBER")

    def test_dropped_detached_part_blocks_green(self):
        two = house()
        cv2.rectangle(two, (400, 300), (480, 400), 255, -1)
        r, _ = self.ok(two, [house()])
        self.assertEqual(r["decision"], "AMBER", r["warnings"])

    def test_opaque_subject_cut_by_frame_never_gets_green(self):
        # Known limit of border-colour segmentation: this may end as a clear error.
        p, report, _ = self.run_cli(house(dy=140), [house(dy=140)])
        if p.returncode == 0:
            self.assertNotEqual(report["decision"], "GREEN")
        else:
            self.assertEqual(p.returncode, 2, p.stderr)
            self.assertIn("--reference-mask", p.stderr)

    def test_subject_touching_frame_border_is_not_green(self):
        ref = self.base / "cut.png"
        save_render(ref, house(dy=140))
        r, _ = self.ok(ref, [house(dy=140)])
        self.assertEqual(r["decision"], "AMBER")

    def test_empty_reference_is_a_clear_error(self):
        blank = np.zeros((256, 256), np.uint8)
        p, report, _ = self.run_cli(blank, [house()])
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertIsNone(report)
        self.assertIn("KOR_HOCA_ERROR", p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_corrupt_reference_is_a_clear_error(self):
        bad = self.base / "bad.png"
        bad.write_bytes(b"not a png")
        p, report, _ = self.run_cli(bad, [house()])
        self.assertEqual(p.returncode, 2, p.stderr)
        self.assertNotIn("Traceback", p.stderr)

    def test_empty_candidate_is_skipped_and_blocks_green(self):
        r, _ = self.ok(house(), [house(), np.zeros((512, 512), np.uint8)])
        self.assertEqual(r["candidate_count"], 1)
        self.assertEqual(r["decision"], "AMBER")


class EngineTests(unittest.TestCase):
    def test_reported_castle_vs_city_numbers_never_green(self):
        sys.path.insert(0, str(S))
        from decision import decide, load_settings
        m = {"shape_iou": .6265, "shape_contour_f1": .0569, "shape_chamfer_px": 30.89,
             "shape_hausdorff95_px": 68.72, "shape_bbox_aspect_similarity": .6074}
        ctx = {"reference_confidence": .99, "model_confidence": .99, "candidate_count": 4,
               "projection": "ORTHO"}
        d = decide(m, ctx, load_settings())
        self.assertEqual(d["decision"], "AMBER")
        self.assertGreaterEqual(len(d["blocking_reasons"]), 2)
        d = decide(m, {**ctx, "candidate_count": 48}, load_settings())
        self.assertEqual(d["decision"], "RED")

    def test_low_segmentation_confidence_downgrades_red(self):
        sys.path.insert(0, str(S))
        from decision import decide, load_settings
        m = {"shape_iou": .2, "shape_contour_f1": .05, "shape_chamfer_px": 40.0,
             "shape_hausdorff95_px": 90.0, "shape_bbox_aspect_similarity": .3}
        d = decide(m, {"reference_confidence": .25, "model_confidence": .99, "candidate_count": 48,
                       "projection": "ORTHO"}, load_settings())
        self.assertEqual((d["decision"], d["confidence"]), ("AMBER", "low"))


class ConfigAndDownstreamTests(Base):
    def test_thresholds_are_configurable(self):
        cfg = json.loads((ROOT / "skills" / "kor-hoca" / "kor-hoca.config.json").read_text(encoding="utf-8"))
        cfg["decision"]["warn"]["contour_f1_min"] = 1.01
        path = self.base / "cfg.json"
        path.write_text(json.dumps(cfg), encoding="utf-8")
        r, _ = self.ok(house(), [house()], extra=["--config", str(path)])
        self.assertEqual(r["decision"], "AMBER")

    def test_html_shows_decision_and_both_families(self):
        _, out = self.ok(comb(), [blob()])
        p = subprocess.run([sys.executable, str(S / "build_html_report.py"), "--report", str(out / "report.json"),
                            "--output", str(out / "i.html")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        html = (out / "i.html").read_text(encoding="utf-8")
        self.assertIn("AMBER", html)
        self.assertLess(html.index("KRİTİK"), html.index("Şekil metrikleri"))
        self.assertIn("Kare (frame) metrikleri", html)

    def test_revision_guard_compares_like_with_like(self):
        # A v2 report scored with the old formula against an identical v3 result.
        r, out = self.ok(comb(), [blob()])
        legacy = r["best_metrics"]["legacy_similarity_score"]
        old = self.base / "old.json"
        old.write_text(json.dumps({"schema_version": 2, "round": "r1",
                                   "best_metrics": {"similarity_score": legacy}}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(S / "revision_guard.py"), "--previous", str(old),
                            "--current", str(out / "report.json")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout)
        self.assertAlmostEqual(json.loads(p.stdout)["delta"], 0.0, places=6)

    def test_multiview_takes_worst_view_decision(self):
        rd = self.base / "mv"
        rd.mkdir()
        save_render(rd / "ortho_az000_el00.png", house())
        save_ref(self.base / "a.png", house())
        save_ref(self.base / "b.png", comb())
        p = subprocess.run([sys.executable, str(S / "compare_multiview.py"), "--render-dir", str(rd),
                            "--output-dir", str(self.base / "mvo"), "--view", f"a={self.base / 'a.png'}",
                            "--view", f"b={self.base / 'b.png'}"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        r = json.loads((self.base / "mvo" / "multiview_report.json").read_text(encoding="utf-8"))
        self.assertEqual(r["schema_version"], 2)
        self.assertEqual([v["decision"] for v in r["views"]], ["AMBER", "AMBER"])
        self.assertEqual(r["decision"], "AMBER")

    def test_progress_and_revision_delta_do_not_mix_score_formulas(self):
        r, out = self.ok(comb(), [blob()])
        legacy = r["best_metrics"]["legacy_similarity_score"]
        rd = Path(r["render_dir"])
        old = self.base / "v2.json"
        old.write_text(json.dumps({"schema_version": 2, "round": "r1", "selected_render": r["selected_render"],
                                   "selected_render_name": r["selected_render_name"],
                                   "best_metrics": {"similarity_score": legacy}}), encoding="utf-8")
        p = subprocess.run([sys.executable, str(S / "track_progress.py"), "--reports", str(old),
                            str(out / "report.json"), "--output-dir", str(self.base / "prog")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        self.assertIn("Toplam değişim: +0.0", (self.base / "prog" / "progress.md").read_text(encoding="utf-8"))
        again, _ = self.ok(comb(), [blob()], extra=["--previous-report", str(old)])
        self.assertAlmostEqual(again["revision_delta"]["score_change"], 0.0, places=6)
        self.assertTrue(rd.is_dir())


if __name__ == "__main__":
    unittest.main()
