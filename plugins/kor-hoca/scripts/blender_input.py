"""GLB/GLTF input for the Blender scripts. The source file is only read, never saved."""
import hashlib
from pathlib import Path

SUPPORTED = (".glb", ".gltf")


def check_input(path):
    p = Path(path).expanduser()
    if p.suffix.lower() not in SUPPORTED:
        raise ValueError(f"Unsupported input '{p.suffix or p.name}'. --input accepts {', '.join(SUPPORTED)}; "
                         "open .blend files with 'blender -b scene.blend'.")
    if not p.is_file():
        raise ValueError(f"Input file not found: {p}")
    return p.resolve()


def load_into_clean_scene(path):
    """Import into an empty in-memory scene and return the provenance record."""
    import bpy
    path = check_input(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    result = bpy.ops.import_scene.gltf(filepath=str(path))
    if "FINISHED" not in result:
        raise ValueError(f"Blender could not import {path.name}")
    return {"path": str(path), "sha256": digest, "format": path.suffix.lower()[1:],
            "import_settings": {"operator": "import_scene.gltf", "options": "Blender defaults",
                                "scene": "empty factory scene"}}
