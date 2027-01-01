"""Dependency and core silhouette-pipeline smoke test; does not require Blender."""
import sys
from pathlib import Path
import tempfile
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills" / "kor-hoca" / "scripts"))
from compare_views import segment_foreground, normalize_mask, compare_masks


def main():
    with tempfile.TemporaryDirectory(prefix="kor-hoca-test-") as tmp:
        tmp = Path(tmp)
        ref = np.full((256, 256, 3), 245, np.uint8)
        cv2.rectangle(ref, (86, 105), (170, 220), (20, 20, 20), -1)
        cv2.fillPoly(ref, [np.array([[74, 108], [128, 50], [182, 108]], np.int32)], (20, 20, 20))
        ref_path = tmp / "reference.png"
        cv2.imwrite(str(ref_path), ref)

        model = np.zeros((256, 256, 4), np.uint8)
        cv2.rectangle(model, (86, 105), (170, 220), (180, 180, 180, 255), -1)
        cv2.fillPoly(model, [np.array([[74, 108], [128, 50], [182, 108]], np.int32)], (180, 180, 180, 255))
        model_path = tmp / "model.png"
        cv2.imwrite(str(model_path), model)

        ref_mask, ref_info = segment_foreground(cv2.imread(str(ref_path), cv2.IMREAD_UNCHANGED))
        model_mask, model_info = segment_foreground(cv2.imread(str(model_path), cv2.IMREAD_UNCHANGED))
        metrics = compare_masks(normalize_mask(ref_mask), normalize_mask(model_mask))
        assert metrics["similarity_score"] > 95, metrics
        assert ref_info["confidence"] > 0 and model_info["confidence"] > 0
        print("KÖR HOCA SMOKE TEST: PASS")
        print(f"Silhouette score: {metrics['similarity_score']:.2f}/100")
        print(f"OpenCV: {cv2.__version__}; NumPy: {np.__version__}")


if __name__ == "__main__":
    main()
