"""Score and GREEN/AMBER/RED decision. The decision does not depend on the score.

RED:   at least two independent critical shape families, with trustworthy evidence.
AMBER: any triggered threshold or any doubt about the evidence.
GREEN: nothing triggered. It covers the visible 2D silhouette only.
"""
import json
import math
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[1] / "kor-hoca.config.json"
SCORE_FORMULA = "iou-contour-boundary-v3"
RANK = {"GREEN": 0, "AMBER": 1, "RED": 2}

# (metric, label, family, direction, warn key, critical key)
GATES = (
    ("shape_contour_f1", "Kontur F1", "contour", "min", "contour_f1_min", "contour_f1_min"),
    ("shape_chamfer_px", "Chamfer (px)", "distance", "max", "chamfer_px_max", "chamfer_px_max"),
    ("shape_hausdorff95_px", "Hausdorff-95 (px)", "distance", "max", "hausdorff95_px_max", "hausdorff95_px_max"),
    ("shape_iou", "IoU", "area", "min", "iou_min", "iou_min"),
    ("shape_bbox_aspect_similarity", "BBox oran benzerliği", "aspect", "min", "bbox_aspect_min", "bbox_aspect_min"),
)


def load_settings(path=None):
    """Defaults come from the plugin config; a user config overrides key by key."""
    base = json.loads(DEFAULT_CONFIG.read_text(encoding="utf-8"))
    settings = base["decision"]
    settings["score_weights"] = base["comparison"]["score_weights"]
    settings["minimum_segmentation_confidence"] = base["review"]["minimum_segmentation_confidence"]
    if path:
        user = json.loads(Path(path).read_text(encoding="utf-8"))
        for key, value in user.get("decision", {}).items():
            unknown = [key] if key not in settings else (
                sorted(set(value) - set(settings[key])) if isinstance(value, dict) else [])
            if unknown:
                raise ValueError(f"Unknown decision setting(s) in {path}: {', '.join(unknown)}")
            settings[key] = {**settings[key], **value} if isinstance(value, dict) else value
        # v1 weights belonged to the old IoU/Dice formula and must not be reused.
        if user.get("schema_version", 1) >= 2:
            settings["score_weights"] = user.get("comparison", {}).get("score_weights", settings["score_weights"])
        review = user.get("review", {})
        settings["minimum_segmentation_confidence"] = review.get(
            "minimum_segmentation_confidence", settings["minimum_segmentation_confidence"])
    return settings


def composite_score(iou, contour_f1, chamfer_px, settings):
    """Dice is left out on purpose: it is a function of IoU and counted overlap twice."""
    w = settings["score_weights"]
    boundary = max(0.0, 1.0 - chamfer_px / settings["chamfer_zero_score_px"]) if math.isfinite(chamfer_px) else 0.0
    total = w["iou"] + w["contour_f1"] + w["boundary"]
    return 100.0 * (w["iou"] * iou + w["contour_f1"] * contour_f1 + w["boundary"] * boundary) / total


def decide(shape, context, settings, frame=None):
    triggered, reasons, critical = [], [], set()
    for metric, label, family, direction, warn_key, crit_key in GATES:
        value = shape[metric]
        for level, limits, key in (("critical", settings["critical"], crit_key), ("warning", settings["warn"], warn_key)):
            limit = limits[key]
            if (value < limit) if direction == "min" else (value > limit):
                sign = "<" if direction == "min" else ">"
                prefix = "KRİTİK" if level == "critical" else "UYARI"
                reasons.append(f"{prefix}: {label} {value:.3f} {sign} {limit}")
                triggered.append({"metric": metric, "value": value, "threshold": limit, "level": level})
                if level == "critical":
                    critical.add(family)
                break

    if frame and frame.get("mode") == "evaluated":
        limits = settings["frame"]
        for metric, value, limit, label in (
                ("frame_scale_ratio", abs(frame["frame_scale_ratio"] - 1.0), limits["scale_tolerance"], "Kare ölçek farkı"),
                ("frame_centroid_distance", frame["frame_centroid_distance"], limits["centroid_max"], "Kare merkez farkı")):
            if value > limit:
                reasons.append(f"UYARI: {label} {value:.3f} > {limit}")
                triggered.append({"metric": metric, "value": frame[metric], "threshold": limit, "level": "warning"})

    minimum = settings["minimum_segmentation_confidence"]
    low_segmentation = context["reference_confidence"] < minimum or context["model_confidence"] < minimum
    unknown_camera = context.get("projection", "unknown") == "unknown"
    thin_coverage = context.get("candidate_count", 0) < settings["min_candidates_for_red"]
    if low_segmentation:
        reasons.append("BELİRSİZ: segmentasyon güveni düşük; maskeleri inceleyin.")
    if unknown_camera:
        reasons.append("BELİRSİZ: kamera/projeksiyon bilinmiyor (views.json eksik).")
    if context.get("touches_border"):
        reasons.append("BELİRSİZ: nesne kare kenarına değiyor; kırpılmış olabilir.")
    if context.get("dropped_foreground_ratio", 0) > settings["dropped_foreground_max"]:
        reasons.append("BELİRSİZ: kopuk parçalar karşılaştırma dışında kaldı "
                       f"(ön planın {context['dropped_foreground_ratio']:.1%} kadarı).")
    if context.get("skipped_candidates"):
        reasons.append(f"BELİRSİZ: {context['skipped_candidates']} aday render boş/okunamadı ve atlandı.")

    # A cut-off or detached part does not excuse a clear mismatch; bad masks or cameras do.
    downgrade = low_segmentation or unknown_camera or thin_coverage
    if len(critical) >= 2 and not downgrade:
        decision, confidence = "RED", "high"
    elif reasons:
        decision, confidence = "AMBER", "low" if (low_segmentation or unknown_camera) else "medium"
        if len(critical) >= 2 and thin_coverage:
            reasons.append(f"BELİRSİZ: yalnızca {context.get('candidate_count', 0)} kamera adayı var; "
                           "RED için kapsam yetersiz, elle inceleyin.")
    else:
        decision, confidence = "GREEN", "medium" if thin_coverage else "high"
    return {"decision": decision, "confidence": confidence, "decision_scope": "2d_silhouette",
            "blocking_reasons": reasons, "thresholds_triggered": triggered}
