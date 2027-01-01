"""Render Claude-authored semantic part polygons as masks and a labeled overlay.

Input JSON schema:
{
  "image_width": 1000, "image_height": 800,
  "parts": [{"id":"roof", "label":"Çatı", "points":[[.1,.1],[.8,.1],[.7,.3]], "confidence":.8}]
}
Polygon coordinates are normalized to [0,1]. This turns the visual decomposition
made by the vision-capable agent into inspectable masks; it does not hallucinate
semantic labels from classical CV alone.
"""
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from io_utils import read_image, write_image, utf8_console


def main():
    utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--image", required=True)
    ap.add_argument("--parts", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    image = read_image(args.image, cv2.IMREAD_COLOR)
    if image is None:
        raise FileNotFoundError(args.image)
    data = json.loads(Path(args.parts).read_text(encoding="utf-8"))
    h, w = image.shape[:2]
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    overlay = image.copy()
    colors = [(40, 180, 240), (210, 120, 50), (80, 210, 100), (190, 90, 210),
              (40, 220, 220), (220, 160, 40), (120, 130, 240), (180, 200, 90)]
    for i, part in enumerate(data.get("parts", [])):
        pts = np.array([[int(max(0, min(1, p[0])) * (w - 1)),
                         int(max(0, min(1, p[1])) * (h - 1))] for p in part.get("points", [])], np.int32)
        if len(pts) < 3:
            continue
        mask = np.zeros((h, w), np.uint8)
        cv2.fillPoly(mask, [pts], 255)
        name = str(part.get("id", f"part_{i+1}")).replace("/", "_").replace("\\", "_")
        write_image(out / f"{name}_mask.png", mask)
        color = colors[i % len(colors)]
        layer = overlay.copy(); layer[mask > 0] = color
        overlay = cv2.addWeighted(overlay, .58, layer, .42, 0)
        cv2.polylines(overlay, [pts], True, color, 2, cv2.LINE_AA)
        x, y = int(pts[:, 0].mean()), int(pts[:, 1].mean())
        cv2.putText(overlay, part.get("label", name), (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                    .55, (20, 20, 20), 2, cv2.LINE_AA)
    write_image(out / "parts_overlay.png", overlay)
    print(f"KOR_HOCA_PARTS_OK: {out.resolve()}")

if __name__ == "__main__":
    main()
