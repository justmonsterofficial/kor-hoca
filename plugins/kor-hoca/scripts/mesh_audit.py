"""Read-only Blender mesh health audit. Run with Blender's embedded Python.
blender -b scene.blend --python mesh_audit.py -- --output mesh-audit.json
"""
import bpy, bmesh, json, sys, os
from datetime import datetime, timezone
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from blender_input import load_into_clean_scene

def args_after_double_dash():
    a=sys.argv
    return a[a.index("--")+1:] if "--" in a else []

def input_path():
    a=args_after_double_dash()
    return a[a.index("--input")+1] if "--input" in a[:-1] else None

def output_path():
    a=args_after_double_dash()
    for i,x in enumerate(a):
        if x=="--output" and i+1<len(a): return a[i+1]
    return "mesh-audit.json"

def main():
    source=load_into_clean_scene(input_path()) if input_path() else {"path":bpy.data.filepath,"format":"blend"}
    selected=[o for o in bpy.context.selected_objects if o.type=="MESH"]
    objects=selected or [o for o in bpy.context.scene.objects if o.type=="MESH" and o.visible_get()]
    if not objects: raise RuntimeError("No selected or visible mesh objects found")
    rows=[]
    for obj in objects:
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        bm.normal_update()
        boundary=sum(1 for e in bm.edges if e.is_boundary)
        non_manifold=sum(1 for e in bm.edges if not e.is_manifold)
        loose_edges=sum(1 for e in bm.edges if len(e.link_faces)==0)
        loose_vertices=sum(1 for v in bm.verts if len(v.link_edges)==0)
        degenerate_faces=sum(1 for f in bm.faces if f.calc_area() <= 1e-12)
        zero_length_edges=sum(1 for e in bm.edges if (e.verts[0].co-e.verts[1].co).length <= 1e-12)
        face_count=len(bm.faces); edge_count=len(bm.edges); vert_count=len(bm.verts)
        bm.free()
        dims=[float(x) for x in obj.dimensions]
        mats=[m.name if m else None for m in obj.data.materials]
        rows.append({"name":obj.name,"mesh_data":obj.data.name,"linked_users":obj.data.users,
          "vertices":vert_count,"edges":edge_count,"faces":face_count,"triangles":sum(max(0,len(p.vertices)-2) for p in obj.data.polygons),
          "dimensions_world":dims,"location_world":[float(x) for x in obj.matrix_world.translation],
          "scale": [float(x) for x in obj.scale],"material_slots":mats,
          "boundary_edges":boundary,"non_manifold_edges":non_manifold,"loose_edges":loose_edges,
          "loose_vertices":loose_vertices,"degenerate_faces":degenerate_faces,"zero_length_edges":zero_length_edges})
    totals={k:sum(x[k] for x in rows) for k in ("vertices","edges","faces","triangles","boundary_edges","non_manifold_edges","loose_edges","loose_vertices","degenerate_faces","zero_length_edges")}
    warnings=[]
    if totals["non_manifold_edges"]: warnings.append("Non-manifold edges detected; whether this is an error depends on intended asset use.")
    if totals["loose_vertices"] or totals["loose_edges"]: warnings.append("Loose geometry detected.")
    if totals["degenerate_faces"] or totals["zero_length_edges"]: warnings.append("Degenerate mesh elements detected.")
    payload={"schema_version":1,"created_utc":datetime.now(timezone.utc).isoformat(),
      "blender_version":bpy.app.version_string,"scope":"selected" if selected else "visible_meshes",
      "source":source,"object_count":len(rows),"totals":totals,"objects":rows,"warnings":warnings,
      "note":"This is a structural diagnostic, not a guarantee of printability, shading quality, rig suitability or game-engine performance."}
    out=output_path(); os.makedirs(os.path.dirname(os.path.abspath(out)),exist_ok=True)
    with open(out,"w",encoding="utf-8") as f: json.dump(payload,f,ensure_ascii=False,indent=2)
    print("KOR_HOCA_MESH_AUDIT_OK:",os.path.abspath(out))
if __name__=="__main__":
    try: main()
    except (ValueError,RuntimeError) as exc:
        print(f"KOR_HOCA_ERROR: {exc}",file=sys.stderr); sys.exit(2)
