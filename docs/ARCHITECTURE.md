# Architecture

```text
User / main Claude modeler
       |
       | reference path + selected Blender objects
       v
GLB/GLTF (--input) or .blend
       v
Blender capture_views.py ----> multi-angle transparent PNGs + views.json
       |
       +--> mesh_audit.py ----> mesh-audit.json (Blender embedded Python)
       |
       v
OpenCV compare_views.py / compare_multiview.py
       |
       +--> decision.py (GREEN/AMBER/RED)
       +--> masks, metrics, overlays, heatmap, candidate CSV, JSON report
       +--> revision_guard.py / track_progress.py
       +--> build_html_report.py / run_manifest.py
       |
v
blind-hoca subagent (read-only)
       |
       v
P0-P3 findings + bounded tasks for main modeler
```

## Separation of responsibilities

- The main modeler owns all mesh edits and revision saves.
- The blind-hoca subagent reads visual evidence and reports findings only.
- Blender scripts capture evidence and inspect topology but do not modify mesh geometry or save the project.
- OpenCV scripts analyze exported images; they do not infer hidden 3D surfaces.

## Data handling

All processing is local by default. No network request or cloud upload is implemented. Reports and run manifests can include absolute local file paths and file hashes; inspect them before publishing publicly. HTML reports embed rendered images as base64 and can become large.
