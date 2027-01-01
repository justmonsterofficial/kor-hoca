"""Kör Hoca: render a multi-angle, multi-projection evidence set from Blender.

Run:
  blender -b scene.blend --python capture_views.py -- \
    --output-dir kor-hoca/round-01 --resolution 768 \
    --azimuth-steps 8 --elevations 0,20,40

Selected mesh objects are used when any are selected; otherwise all visible mesh
objects are included. Non-scope mesh objects are temporarily hidden from render.
Mesh geometry is never edited and the .blend file is never saved by this script.
"""
import bpy
import sys
import os
import json
import math
from datetime import datetime, timezone
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_input import load_into_clean_scene  # noqa: E402


def cli_args():
    args = sys.argv
    return args[args.index("--") + 1:] if "--" in args else []


def parse_args():
    raw = cli_args()
    out = {"output_dir": "kor-hoca/evidence", "resolution": 768,
           "azimuth_steps": 8, "elevations": [0, 20, 40],
           "projections": ["ORTHO", "PERSP"], "input": None, "engine": None}
    i = 0
    while i < len(raw):
        if raw[i] == "--output-dir" and i + 1 < len(raw):
            out["output_dir"] = raw[i + 1]; i += 2
        elif raw[i] == "--resolution" and i + 1 < len(raw):
            out["resolution"] = max(256, min(2048, int(raw[i + 1]))); i += 2
        elif raw[i] == "--azimuth-steps" and i + 1 < len(raw):
            out["azimuth_steps"] = max(4, min(24, int(raw[i + 1]))); i += 2
        elif raw[i] == "--elevations" and i + 1 < len(raw):
            out["elevations"] = [float(x.strip()) for x in raw[i + 1].split(",") if x.strip()]; i += 2
        elif raw[i] == "--projections" and i + 1 < len(raw):
            values = [x.strip().upper() for x in raw[i + 1].split(",")]
            out["projections"] = [x for x in values if x in ("ORTHO", "PERSP")] or ["ORTHO", "PERSP"]
            i += 2
        elif raw[i] == "--input" and i + 1 < len(raw):
            out["input"] = raw[i + 1]; i += 2
        elif raw[i] == "--engine" and i + 1 < len(raw):
            out["engine"] = raw[i + 1].upper(); i += 2
        else:
            i += 1
    return out


def bounds_for(objects):
    points = []
    for obj in objects:
        for corner in obj.bound_box:
            points.append(obj.matrix_world @ Vector(corner))
    if not points:
        raise RuntimeError("No mesh bounds found. Select the asset mesh objects.")
    mins = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    maxs = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return mins, maxs


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    cfg = parse_args()
    source = load_into_clean_scene(cfg["input"]) if cfg["input"] else {
        "path": bpy.data.filepath, "format": "blend"}
    os.makedirs(cfg["output_dir"], exist_ok=True)
    scene = bpy.context.scene
    selected = [o for o in bpy.context.selected_objects if o.type == "MESH" and not o.hide_render]
    all_visible = [o for o in scene.objects if o.type == "MESH" and not o.hide_render]
    meshes = selected or all_visible
    if not meshes:
        raise RuntimeError("No visible mesh objects. Select the model meshes and retry.")

    mins, maxs = bounds_for(meshes)
    center = (mins + maxs) * 0.5
    dims = maxs - mins
    # Frame the bounding sphere so no azimuth/elevation can clip the subject.
    radius = max(dims.length / 2.0, 0.001)
    ortho_scale = radius * 2.0 * 1.08
    # 50 mm on a 36 mm sensor is about a 39.6 degree horizontal field of view.
    perspective_distance = radius / math.sin(math.radians(39.6 / 2.0)) * 1.08

    old_camera = scene.camera
    old_render = {
        "resolution_x": scene.render.resolution_x,
        "resolution_y": scene.render.resolution_y,
        "resolution_percentage": scene.render.resolution_percentage,
        "filepath": scene.render.filepath,
        "film_transparent": scene.render.film_transparent,
        "file_format": scene.render.image_settings.file_format,
        "color_mode": scene.render.image_settings.color_mode,
        "color_depth": scene.render.image_settings.color_depth,
        "engine": scene.render.engine,
    }
    old_hidden = {o.name: o.hide_render for o in scene.objects if o.type == "MESH"}

    cam_data = bpy.data.cameras.new("KH_TEMP_CAMERA_DATA")
    cam = bpy.data.objects.new("KH_TEMP_CAMERA", cam_data)
    scene.collection.objects.link(cam)
    cam.data.lens = 50
    cam.data.sensor_width = 36
    scene.camera = cam

    # Restrict the capture to the chosen asset scope, without changing geometry.
    scope_names = {o.name for o in meshes}
    for obj in scene.objects:
        if obj.type == "MESH":
            obj.hide_render = obj.name not in scope_names

    scene.render.resolution_x = cfg["resolution"]
    scene.render.resolution_y = cfg["resolution"]
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True

    # An imported file has no render setup. Cycles also works headless without a GPU.
    engine = cfg["engine"] or ("CYCLES" if cfg["input"] else None)
    if engine:
        scene.render.engine = engine
    if scene.render.engine == "CYCLES" and engine:  # only when Kör Hoca chose the engine
        scene.cycles.samples = 16
        scene.cycles.use_denoising = False  # some builds ship without OpenImageDenoise
    if cfg["input"]:
        # Temporary light so the renders are readable by eye; silhouettes use alpha only.
        sun = bpy.data.objects.new("KH_TEMP_SUN", bpy.data.lights.new("KH_TEMP_SUN", "SUN"))
        sun.data.energy = 3.0
        sun.rotation_euler = (math.radians(45), 0.0, math.radians(35))
        scene.collection.objects.link(sun)
        # Ambient fill so that back and side views are not black.
        scene.world = bpy.data.worlds.new("KH_TEMP_WORLD")
        scene.world.use_nodes = True
        background = scene.world.node_tree.nodes["Background"]
        background.inputs["Color"].default_value = (0.5, 0.5, 0.5, 1.0)
        background.inputs["Strength"].default_value = 1.0

    rows = []
    try:
        for projection in cfg["projections"]:
            cam.data.type = projection
            if projection == "ORTHO":
                cam.data.ortho_scale = ortho_scale
            else:
                cam.data.lens = 50
                cam.data.clip_end = max(perspective_distance * 10, 1000)

            for elevation in cfg["elevations"]:
                el = math.radians(elevation)
                for idx in range(cfg["azimuth_steps"]):
                    azimuth = idx * 360.0 / cfg["azimuth_steps"]
                    az = math.radians(azimuth)
                    direction = Vector((math.sin(az) * math.cos(el),
                                        -math.cos(az) * math.cos(el),
                                        math.sin(el))).normalized()
                    distance = perspective_distance if projection == "PERSP" else radius * 5.0
                    cam.location = center + direction * distance
                    look_at(cam, center)
                    filename = f"{projection.lower()}_az{int(round(azimuth)) % 360:03d}_el{int(round(elevation)):02d}.png"
                    scene.render.filepath = os.path.join(cfg["output_dir"], filename)
                    bpy.ops.render.render(write_still=True)
                    rows.append({"file": filename, "projection": projection,
                                 "azimuth_deg": azimuth, "elevation_deg": elevation})

        meta = {
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "blender_version": bpy.app.version_string,
            "resolution": cfg["resolution"],
            "renderer": {"engine": scene.render.engine,
                         "samples": scene.cycles.samples if scene.render.engine == "CYCLES" else None,
                         "film_transparent": True},
            "camera": {"lens_mm": 50, "sensor_width_mm": 36, "ortho_scale": ortho_scale,
                       "perspective_distance": perspective_distance, "projections": cfg["projections"]},
            "source": source,
            "object_names": sorted(scope_names),
            "bounds_min": list(mins), "bounds_max": list(maxs),
            "center": list(center), "dimensions": list(dims),
            "candidates": rows,
        }
        with open(os.path.join(cfg["output_dir"], "views.json"), "w", encoding="utf-8") as f:
            json.dump(meta, f, ensure_ascii=False, indent=2)
        print(f"KOR_HOCA_CAPTURE_OK: {os.path.abspath(cfg['output_dir'])} ({len(rows)} views)")
    finally:
        scene.camera = old_camera
        for key, value in old_render.items():
            if key == "resolution_x": scene.render.resolution_x = value
            elif key == "resolution_y": scene.render.resolution_y = value
            elif key == "resolution_percentage": scene.render.resolution_percentage = value
            elif key == "filepath": scene.render.filepath = value
            elif key == "film_transparent": scene.render.film_transparent = value
            elif key == "file_format": scene.render.image_settings.file_format = value
            elif key == "color_mode": scene.render.image_settings.color_mode = value
            elif key == "color_depth": scene.render.image_settings.color_depth = value
            elif key == "engine": scene.render.engine = value
        for obj in scene.objects:
            if obj.name in old_hidden:
                obj.hide_render = old_hidden[obj.name]
        bpy.data.objects.remove(cam, do_unlink=True)
        if cam_data.users == 0:
            bpy.data.cameras.remove(cam_data)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, RuntimeError) as exc:
        print(f"KOR_HOCA_ERROR: {exc}", file=sys.stderr)
        sys.exit(2)
