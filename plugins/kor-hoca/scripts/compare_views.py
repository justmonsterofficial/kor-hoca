"""Compare a reference silhouette with all Blender candidate renders.

Dependencies: Python 3.9+, numpy, opencv-python-headless.
Example:
  python compare_views.py --reference references/target.png \
    --render-dir kor-hoca/round-01 --output-dir kor-hoca/round-01/analysis
Optional manual mask (white=subject): --reference-mask reference_mask.png
Optional previous report for same-camera revision delta: --previous-report .../report.json
"""
import argparse
import hashlib
import csv
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone

import cv2
import numpy as np
from io_utils import read_image, write_image, utf8_console

from decision import SCORE_FORMULA, composite_score, decide, load_settings


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_image(path):
    image = read_image(path, cv2.IMREAD_UNCHANGED)
    if image is None:
        raise FileNotFoundError(f"Could not read image: {path}")
    return image


def largest_component(mask):
    num, labels, stats, _ = cv2.connectedComponentsWithStats((mask > 0).astype(np.uint8), 8)
    if num <= 1:
        return (mask > 0).astype(np.uint8) * 255
    idx = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
    return (labels == idx).astype(np.uint8) * 255


def keep_largest(mask, info):
    """Keep the main subject and record what that choice discarded."""
    kept = largest_component(mask)
    total = int(np.count_nonzero(mask))
    info["dropped_foreground_ratio"] = 1.0 - np.count_nonzero(kept) / total if total else 0.0
    info["touches_image_border"] = bool(kept[0, :].any() or kept[-1, :].any()
                                        or kept[:, 0].any() or kept[:, -1].any())
    return kept, info


def alpha_mask(img):
    if img.ndim == 3 and img.shape[2] == 4:
        alpha = img[:, :, 3]
        if np.min(alpha) < 245 or np.max(alpha) - np.min(alpha) > 8:
            return (alpha > 12).astype(np.uint8) * 255, {"method": "alpha", "confidence": 0.99}
    return None


def segment_foreground(img, manual_mask=None):
    if manual_mask:
        m = read_image(manual_mask, cv2.IMREAD_GRAYSCALE)
        if m is None:
            raise FileNotFoundError(f"Could not read manual mask: {manual_mask}")
        if m.shape[:2] != img.shape[:2]:
            m = cv2.resize(m, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_NEAREST)
        return keep_largest((m > 127).astype(np.uint8) * 255, {"method": "manual-mask", "confidence": 1.0})

    a = alpha_mask(img)
    if a is not None:
        return keep_largest(a[0], a[1])

    bgr = img[:, :, :3] if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
    lab = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    h, w = lab.shape[:2]
    band = max(2, int(min(h, w) * 0.035))
    border = np.concatenate([lab[:band].reshape(-1, 3), lab[-band:].reshape(-1, 3),
                             lab[:, :band].reshape(-1, 3), lab[:, -band:].reshape(-1, 3)], axis=0)
    bg = np.median(border, axis=0)
    dist = np.linalg.norm(lab - bg, axis=2)
    border_dist = np.linalg.norm(border - bg, axis=1)
    threshold = max(9.0, float(np.percentile(border_dist, 99.0)) + 5.0)
    rough = (dist > threshold).astype(np.uint8) * 255
    rough = cv2.morphologyEx(rough, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8), iterations=2)
    unfiltered = rough
    rough = largest_component(rough)
    area_ratio = float(np.count_nonzero(rough)) / float(h * w)

    # When border-color separation is unreliable, use GrabCut with a centered ROI.
    used = "border-color+largest-component"
    if area_ratio < 0.008 or area_ratio > 0.94:
        gc_mask = np.zeros((h, w), np.uint8) + cv2.GC_PR_BGD
        margin_x, margin_y = max(2, int(w * .025)), max(2, int(h * .025))
        rect = (margin_x, margin_y, max(1, w - 2 * margin_x), max(1, h - 2 * margin_y))
        try:
            bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
            cv2.grabCut(bgr, gc_mask, rect, bgd, fgd, 6, cv2.GC_INIT_WITH_RECT)
            rough = np.where((gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
            unfiltered = rough
            used = "grabcut-rectangle-fallback"
        except cv2.error:
            used = "border-color-low-confidence"

    rough = cv2.morphologyEx(rough, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8), iterations=2)
    rough = cv2.morphologyEx(rough, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=1)
    rough = largest_component(rough)
    unfiltered = cv2.morphologyEx(unfiltered, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8), iterations=1)
    _, dropped = keep_largest(unfiltered, {})
    final_ratio = float(np.count_nonzero(rough)) / float(h * w)
    touches = bool(np.any(rough[0, :]) or np.any(rough[-1, :]) or np.any(rough[:, 0]) or np.any(rough[:, -1]))
    confidence = 0.82 if used.startswith("border") and 0.01 < final_ratio < .90 and not touches else 0.62
    if final_ratio < .003 or final_ratio > .97:
        confidence = 0.25
    return rough, {"method": used, "confidence": confidence, "foreground_ratio": final_ratio,
                   "dropped_foreground_ratio": dropped["dropped_foreground_ratio"],
                   "touches_image_border": touches, "background_lab_median": [float(x) for x in bg]}


def normalize_mask(mask, size=512, margin=22):
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        raise ValueError("Foreground mask is empty; segmentation could not find the subject.")
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    crop = mask[y0:y1, x0:x1]
    target = size - 2 * margin
    scale = min(target / crop.shape[1], target / crop.shape[0])
    nw, nh = max(1, int(round(crop.shape[1] * scale))), max(1, int(round(crop.shape[0] * scale)))
    resized = cv2.resize(crop, (nw, nh), interpolation=cv2.INTER_NEAREST)
    canvas = np.zeros((size, size), np.uint8)
    ox, oy = (size - nw) // 2, (size - nh) // 2
    canvas[oy:oy + nh, ox:ox + nw] = resized
    return canvas


def contour_f1(a, b, tolerance=4):
    ea = cv2.morphologyEx(a, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    eb = cv2.morphologyEx(b, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    da = cv2.distanceTransform((ea == 0).astype(np.uint8), cv2.DIST_L2, 3)
    db = cv2.distanceTransform((eb == 0).astype(np.uint8), cv2.DIST_L2, 3)
    pa = ea > 0
    pb = eb > 0
    if not pa.any() or not pb.any():
        return 0.0
    precision = float(np.mean(da[pb] <= tolerance))
    recall = float(np.mean(db[pa] <= tolerance))
    return 2 * precision * recall / (precision + recall + 1e-9)


def _mask_shape(mask):
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return {"bbox_aspect_ratio": 0.0, "foreground_area_ratio": 0.0,
                "centroid_x": 0.0, "centroid_y": 0.0}
    width = max(1, int(xs.max() - xs.min() + 1))
    height = max(1, int(ys.max() - ys.min() + 1))
    return {
        "bbox_aspect_ratio": float(width / height),
        "foreground_area_ratio": float(np.count_nonzero(mask) / mask.size),
        "centroid_x": float(xs.mean() / max(1, mask.shape[1] - 1)),
        "centroid_y": float(ys.mean() / max(1, mask.shape[0] - 1)),
    }


def frame_compare(ref_raw, model_raw, size=512):
    """Size and position inside the source frames. Frames are padded to a square, never cropped."""
    def describe(mask):
        h, w = mask.shape[:2]
        side = max(h, w)
        canvas = np.zeros((side, side), np.uint8)
        canvas[(side - h) // 2:(side - h) // 2 + h, (side - w) // 2:(side - w) // 2 + w] = mask
        ys, xs = np.nonzero(canvas)
        box = [xs.min() / side, ys.min() / side, (xs.max() - xs.min() + 1) / side, (ys.max() - ys.min() + 1) / side]
        return {"bbox": [float(v) for v in box], "area_fraction": float(len(xs) / canvas.size),
                "centroid": [float((xs.mean() + .5) / side), float((ys.mean() + .5) / side)],
                "source_size": [int(w), int(h)],
                }, cv2.resize(canvas, (size, size), interpolation=cv2.INTER_NEAREST) > 0

    ref, ref_small = describe(ref_raw)
    model, model_small = describe(model_raw)
    union = np.count_nonzero(ref_small | model_small)
    return {"frame_scale_ratio": float(np.sqrt(model["area_fraction"] / ref["area_fraction"])),
            "frame_centroid_distance": float(np.hypot(ref["centroid"][0] - model["centroid"][0],
                                                      ref["centroid"][1] - model["centroid"][1])),
            "frame_iou": float(np.count_nonzero(ref_small & model_small) / union) if union else 0.0,
            "reference": ref, "model": model}


def compare_masks(ref, model, settings=None):
    """Compare normalized binary silhouettes; all distance metrics are in 512px-space."""
    intersection = int(np.count_nonzero((ref > 0) & (model > 0)))
    union = int(np.count_nonzero((ref > 0) | (model > 0)))
    ref_area = int(np.count_nonzero(ref))
    model_area = int(np.count_nonzero(model))
    iou = intersection / union if union else 0.0
    dice = 2 * intersection / (ref_area + model_area + 1e-9)
    cf1 = contour_f1(ref, model)

    edge_ref = cv2.morphologyEx((ref > 0).astype(np.uint8) * 255, cv2.MORPH_GRADIENT,
                                np.ones((3, 3), np.uint8)) > 0
    edge_model = cv2.morphologyEx((model > 0).astype(np.uint8) * 255, cv2.MORPH_GRADIENT,
                                  np.ones((3, 3), np.uint8)) > 0
    if edge_ref.any() and edge_model.any():
        dt_ref = cv2.distanceTransform((~edge_ref).astype(np.uint8), cv2.DIST_L2, 3)
        dt_model = cv2.distanceTransform((~edge_model).astype(np.uint8), cv2.DIST_L2, 3)
        d_ref_to_model = dt_model[edge_ref]
        d_model_to_ref = dt_ref[edge_model]
        chamfer = float((d_ref_to_model.mean() + d_model_to_ref.mean()) / 2.0)
        distances = np.concatenate([d_ref_to_model, d_model_to_ref])
        hausdorff95 = float(np.percentile(distances, 95))
    else:
        chamfer, hausdorff95 = float('inf'), float('inf')

    ref_shape, model_shape = _mask_shape(ref), _mask_shape(model)
    aspect_a, aspect_b = ref_shape['bbox_aspect_ratio'], model_shape['bbox_aspect_ratio']
    aspect_similarity = (min(aspect_a, aspect_b) / max(aspect_a, aspect_b)) if aspect_a > 0 and aspect_b > 0 else 0.0
    area_ratio = (model_area / ref_area) if ref_area else 0.0
    centroid_distance = float(np.hypot(ref_shape['centroid_x'] - model_shape['centroid_x'],
                                       ref_shape['centroid_y'] - model_shape['centroid_y']))
    score = composite_score(iou, cf1, chamfer, settings or load_settings())
    legacy_score = 100.0 * (0.60 * iou + 0.25 * dice + 0.15 * cf1)
    pixel_disagreement = 1.0 - dice
    return {"iou": iou, "dice": dice, "contour_f1": cf1,
            "similarity_score": score, "legacy_similarity_score": legacy_score,
            "pixel_disagreement": pixel_disagreement,
            "chamfer_distance_px": chamfer, "hausdorff95_px": hausdorff95,
            "bbox_aspect_similarity": aspect_similarity, "foreground_area_ratio": area_ratio,
            "centroid_distance_normalized": centroid_distance,
            "reference_shape": ref_shape, "model_shape": model_shape}


def save_visuals(ref, model, outdir, prefix="best"):
    outdir.mkdir(parents=True, exist_ok=True)
    h, w = ref.shape
    overlay = np.full((h, w, 3), 238, np.uint8)
    overlap = (ref > 0) & (model > 0)
    ref_only = (ref > 0) & (model == 0)
    model_only = (model > 0) & (ref == 0)
    overlay[overlap] = (65, 165, 75)       # shared silhouette: green
    overlay[ref_only] = (40, 70, 230)      # missing from model: red
    overlay[model_only] = (230, 150, 30)   # excess in model: blue/orange tint
    cv2.putText(overlay, "GREEN overlap | RED missing | BLUE extra", (12, h - 12),
                cv2.FONT_HERSHEY_SIMPLEX, .42, (20, 20, 20), 1, cv2.LINE_AA)
    write_image(outdir / f"{prefix}_overlay.png", overlay)

    mismatch = np.abs(ref.astype(np.int16) - model.astype(np.int16)).astype(np.uint8)
    heat = cv2.applyColorMap(mismatch, cv2.COLORMAP_INFERNO)
    write_image(outdir / f"{prefix}_heatmap.png", heat)
    side = np.full((h, w * 2, 3), 245, np.uint8)
    side[:, :w] = cv2.cvtColor(ref, cv2.COLOR_GRAY2BGR)
    side[:, w:] = cv2.cvtColor(model, cv2.COLOR_GRAY2BGR)
    cv2.putText(side, "REFERENCE", (12, 24), cv2.FONT_HERSHEY_SIMPLEX, .6, (30, 30, 30), 1, cv2.LINE_AA)
    cv2.putText(side, "MODEL", (w + 12, 24), cv2.FONT_HERSHEY_SIMPLEX, .6, (30, 30, 30), 1, cv2.LINE_AA)
    write_image(outdir / f"{prefix}_side_by_side.png", side)


def shape_family(metrics):
    return {"shape_similarity_score": metrics["similarity_score"], "shape_iou": metrics["iou"],
            "shape_dice": metrics["dice"], "shape_contour_f1": metrics["contour_f1"],
            "shape_chamfer_px": metrics["chamfer_distance_px"], "shape_hausdorff95_px": metrics["hausdorff95_px"],
            "shape_bbox_aspect_similarity": metrics["bbox_aspect_similarity"]}


def evaluate(metrics, ref_raw, ref_seg, model_raw, model_seg, projection, candidate_count,
             skipped, same_framing, settings):
    """Both metric families and the decision for one reference/render pair."""
    shape = shape_family(metrics)
    frame = {"mode": "evaluated" if same_framing else "diagnostic", **frame_compare(ref_raw, model_raw)}
    segs = (ref_seg, model_seg)
    context = {"reference_confidence": ref_seg.get("confidence", 0), "model_confidence": model_seg.get("confidence", 0),
               "projection": projection, "candidate_count": candidate_count, "skipped_candidates": skipped,
               "touches_border": any(s.get("touches_image_border") for s in segs),
               "dropped_foreground_ratio": max(s.get("dropped_foreground_ratio", 0) for s in segs)}
    return {"shape_metrics": shape, "frame_metrics": frame, **decide(shape, context, settings, frame)}


def listed_only(candidates, meta):
    """Ignore renders left over from an earlier capture into the same folder."""
    listed = {row.get("file") for row in meta.get("candidates", [])}
    return [p for p in candidates if p.name in listed] if listed else candidates


def read_candidate_info(filename, meta):
    info = next((x for x in meta.get("candidates", []) if x.get("file") == filename), {})
    return info


def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--reference", required=True)
    ap.add_argument("--render-dir", required=True)
    ap.add_argument("--output-dir", required=True)
    ap.add_argument("--reference-mask")
    ap.add_argument("--previous-report")
    ap.add_argument("--round", default=None)
    ap.add_argument("--config", help="kor-hoca.config.json overriding thresholds and weights")
    ap.add_argument("--same-framing", action="store_true",
                    help="reference and renders share camera/framing, so frame metrics may block GREEN")
    args = ap.parse_args()
    try:
        run(args)
    except (OSError, ValueError, RuntimeError) as exc:
        hint = (" If the subject touches the frame edge or the background is busy, pass --reference-mask."
                if "mask is empty" in str(exc).lower() or "render is empty" in str(exc).lower() else "")
        print(f"KOR_HOCA_ERROR: {exc}{hint}", file=sys.stderr)
        return 2
    return 0


def run(args):
    settings = load_settings(args.config)
    ref_path, render_dir, outdir = Path(args.reference), Path(args.render_dir), Path(args.output_dir)
    outdir.mkdir(parents=True, exist_ok=True)
    ref_img = load_image(ref_path)
    ref_mask_raw, ref_seg = segment_foreground(ref_img, args.reference_mask)
    ref_mask = normalize_mask(ref_mask_raw)
    write_image(outdir / "reference_mask.png", ref_mask)

    meta_path = render_dir / "views.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    candidates = sorted([p for p in render_dir.glob("*.png") if p.name not in ("reference_mask.png",)])
    # Do not accidentally compare prior analysis output images.
    candidates = [p for p in candidates if p.name.startswith(("ortho_", "persp_"))]
    candidates = listed_only(candidates, meta)
    if not candidates:
        raise RuntimeError(f"No candidate views found in {render_dir}. Run capture_views.py first.")

    results, cached_masks, raw_masks, skipped = [], {}, {}, []
    for path in candidates:
        try:
            raw, seg_info = segment_foreground(load_image(path))
            norm = normalize_mask(raw)
        except (OSError, ValueError):
            skipped.append(path.name)
            continue
        metrics = compare_masks(ref_mask, norm, settings)
        raw_masks[path.name] = raw
        info = read_candidate_info(path.name, meta)
        row = {"file": path.name, "projection": info.get("projection", "unknown"),
               "azimuth_deg": info.get("azimuth_deg"), "elevation_deg": info.get("elevation_deg"),
               **metrics, "segmentation": seg_info}
        results.append(row)
        cached_masks[path.name] = norm

    if not results:
        raise ValueError(f"Every candidate render is empty or unreadable: {', '.join(skipped)}")
    results.sort(key=lambda x: x["similarity_score"], reverse=True)
    best = results[0]
    best_mask = cached_masks[best["file"]]
    save_visuals(ref_mask, best_mask, outdir, "best")
    write_image(outdir / "best_model_mask.png", best_mask)

    verdict = evaluate(best, ref_mask_raw, ref_seg, raw_masks[best["file"]], best["segmentation"],
                       best["projection"], len(results), len(skipped), args.same_framing, settings)

    csv_path = outdir / "candidate_scores.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["file", "projection", "azimuth_deg", "elevation_deg",
                                               "similarity_score", "legacy_similarity_score", "iou", "dice", "contour_f1", "pixel_disagreement",
                                               "chamfer_distance_px", "hausdorff95_px", "bbox_aspect_similarity",
                                               "foreground_area_ratio", "centroid_distance_normalized"])
        writer.writeheader()
        for row in results:
            writer.writerow({k: row.get(k) for k in writer.fieldnames})

    report = {
        "schema_version": 3,
        "score_formula": SCORE_FORMULA,
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "round": args.round or render_dir.name,
        "reference": str(ref_path.resolve()),
        "reference_sha256": sha256_file(ref_path),
        "selected_render_sha256": sha256_file(render_dir / best["file"]),
        "render_dir": str(render_dir.resolve()),
        "selected_render": str((render_dir / best["file"]).resolve()),
        "selected_render_name": best["file"],
        "selected_projection": best["projection"],
        "selected_azimuth_deg": best["azimuth_deg"],
        "selected_elevation_deg": best["elevation_deg"],
        "reference_segmentation": ref_seg,
        "candidate_count": len(results),
        "best_metrics": {k: best[k] for k in ("similarity_score", "legacy_similarity_score", "iou", "dice", "contour_f1", "pixel_disagreement",
                                               "chamfer_distance_px", "hausdorff95_px", "bbox_aspect_similarity",
                                               "foreground_area_ratio", "centroid_distance_normalized")},
        "best_candidate_segmentation": best["segmentation"],
        "top_candidates": results[:10],
        "all_candidates_csv": str(csv_path.resolve()),
        "visuals": {"overlay": str((outdir / "best_overlay.png").resolve()),
                    "heatmap": str((outdir / "best_heatmap.png").resolve()),
                    "side_by_side": str((outdir / "best_side_by_side.png").resolve())},
        "skipped_candidates": skipped,
        # Copied from capture metadata; "unknown" is never guessed.
        "render_info": {key: meta.get(key, "unknown") for key in
                        ("blender_version", "renderer", "resolution", "camera", "source")},
        **verdict,
        "warnings": list(verdict["blocking_reasons"])
    }
    # Same-camera comparison isolates the revision delta from camera-selection changes.
    if args.previous_report:
        prev_path = Path(args.previous_report)
        prev = json.loads(prev_path.read_text(encoding="utf-8"))
        same_name = prev.get("selected_render_name")
        current_same_camera = render_dir / same_name if same_name else None
        previous_best_path = Path(prev.get("selected_render", "")) if prev.get("selected_render") else None
        if current_same_camera and current_same_camera.exists() and previous_best_path and previous_best_path.exists():
            # Compare the old model's selected render against the new model rendered
            # from exactly that same camera/projection candidate.
            prev_raw, prev_seg = segment_foreground(load_image(previous_best_path))
            current_raw, current_seg = segment_foreground(load_image(current_same_camera))
            prev_mask = normalize_mask(prev_raw)
            current_mask = normalize_mask(current_raw)
            delta = compare_masks(prev_mask, current_mask, settings)
            # Scores from different formulas are not comparable: fall back to the legacy one.
            same_formula = prev.get("score_formula") == SCORE_FORMULA
            score_key = "similarity_score" if same_formula else "legacy_similarity_score"
            prev_best = prev.get("best_metrics", {})
            prev_score = float(prev_best.get(score_key, prev_best.get("similarity_score", 0)))
            # Current-vs-previous changed pixels: yellow = newly added, magenta = removed.
            added = (current_mask > 0) & (prev_mask == 0)
            removed = (prev_mask > 0) & (current_mask == 0)
            canvas = np.full((512, 512, 3), 238, np.uint8)
            canvas[(current_mask > 0) & (prev_mask > 0)] = (90, 160, 90)
            canvas[added] = (0, 220, 255)
            canvas[removed] = (220, 0, 220)
            write_image(outdir / "revision_delta.png", canvas)
            report["revision_delta"] = {
                "comparison_camera": same_name,
                "previous_round": prev.get("round"),
                "score_compared": score_key,
                "previous_similarity_score": prev_score,
                "current_similarity_score": best[score_key],
                "score_change": best[score_key] - prev_score,
                "same_camera_shape_iou": delta["iou"],
                "same_camera_shape_dice": delta["dice"],
                "changed_pixel_ratio": delta["pixel_disagreement"],
                "previous_segmentation": prev_seg,
                "current_segmentation": current_seg,
                "visual": str((outdir / "revision_delta.png").resolve())
            }
        else:
            report["warnings"].append("Previous report's selected render or the matching camera candidate is unavailable; same-camera revision delta skipped.")

    (outdir / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    frame = report["frame_metrics"]
    md = [f"# Kör Hoca silhouette analysis — {report['round']}", "",
          f"## Karar: {report['decision']} (güven: {report['confidence']})", "",
          *([f"- {x}" for x in report["warnings"]] or ["- Tetiklenen eşik yok."]),
          "- Karar yalnızca görünür 2D silueti kapsar.", "",
          f"- Best view: `{best['file']}` ({best['projection']}, azimuth {best['azimuth_deg']}°, elevation {best['elevation_deg']}°)",
          f"- Reference segmentation: {ref_seg['method']} (confidence {ref_seg['confidence']:.2f})", "",
          "## Şekil metrikleri (kırpılmış ve normalize)",
          f"- Similarity: **{best['similarity_score']:.1f}/100** (eski formül: {best['legacy_similarity_score']:.1f})",
          f"- IoU: {best['iou']:.3f}", f"- Dice: {best['dice']:.3f}", f"- Contour F1: {best['contour_f1']:.3f}",
          f"- Symmetric Chamfer: {best['chamfer_distance_px']:.2f}px",
          f"- Hausdorff 95: {best['hausdorff95_px']:.2f}px",
          f"- Bounding-box aspect similarity: {best['bbox_aspect_similarity']:.3f}", "",
          "## Kare (frame) metrikleri",
          f"- Mod: {frame['mode']}" + (" (karara etki etmez)" if frame["mode"] == "diagnostic" else ""),
          f"- Ölçek oranı (model/referans): {frame['frame_scale_ratio']:.3f}",
          f"- Merkez farkı (kare kenarına oranla): {frame['frame_centroid_distance']:.3f}",
          f"- Kare IoU: {frame['frame_iou']:.3f}", "",
          "## Visual evidence", "- `best_overlay.png`: green overlap, red missing model area, blue extra model area.",
          "- `best_heatmap.png`: pixel mismatch heatmap.", "- `best_side_by_side.png`: normalized masks side by side.", "- `candidate_scores.csv`: all camera/projection candidates.", ""]
    if report.get("revision_delta"):
        md += ["## Revision delta", f"- Score change: {report['revision_delta']['score_change']:+.1f}",
               f"- Same-camera changed-pixel ratio: {report['revision_delta']['changed_pixel_ratio']:.3f}",
               "- `revision_delta.png`: yellow = newly added silhouette, magenta = removed silhouette.", ""]
    (outdir / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"best_view": best["file"], "score": round(best["similarity_score"], 2),
                      "decision": report["decision"],
                      "report": str((outdir / "report.json").resolve())}, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
