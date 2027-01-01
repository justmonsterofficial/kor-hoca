"""Image and console I/O that also works with non-ASCII paths (notably on Windows)."""
import sys
from pathlib import Path

import cv2
import numpy as np


def utf8_console():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def read_image(path, flags=cv2.IMREAD_UNCHANGED):
    """Return an 8-bit image, or None if the file cannot be read or decoded."""
    try:
        data = np.fromfile(str(path), np.uint8)
    except OSError:
        return None
    image = cv2.imdecode(data, flags) if data.size else None
    if image is not None and image.dtype == np.uint16:
        image = (image // 257).astype(np.uint8)
    return image


def write_image(path, image):
    path = Path(path)
    ok, data = cv2.imencode(path.suffix or ".png", image)
    if not ok:
        raise OSError(f"Could not encode image: {path}")
    data.tofile(str(path))
