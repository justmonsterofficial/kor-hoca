"""Compare several named reference views against Blender candidate renders.
Usage: python compare_multiview.py --render-dir round-01 --output-dir round-01/multiview \
  --view front=refs/front.png --view side=refs/side.png --view back=refs/back.png
Optional weights: --weight front=1.0 --weight side=1.2
"""
import argparse, csv, json, sys
from pathlib import Path
import cv2
from io_utils import utf8_console
from compare_views import load_image, listed_only, segment_foreground, normalize_mask, compare_masks, save_visuals, read_candidate_info, evaluate
from decision import RANK, SCORE_FORMULA, load_settings

def parse_pair(value, kind):
    if "=" not in value: raise ValueError(f"{kind} must be NAME=VALUE")
    a,b=value.split("=",1); return a.strip(),b.strip()

def main():
    utf8_console()
    ap=argparse.ArgumentParser()
    ap.add_argument("--render-dir",required=True); ap.add_argument("--output-dir",required=True)
    ap.add_argument("--view",action="append",required=True,help="name=path; repeat for each reference view")
    ap.add_argument("--weight",action="append",default=[],help="name=1.0")
    ap.add_argument("--minimum-confidence",type=float)
    ap.add_argument("--config"); ap.add_argument("--same-framing",action="store_true")
    args=ap.parse_args()
    try: run(args)
    except (OSError,ValueError,RuntimeError) as exc:
        print(f"KOR_HOCA_ERROR: {exc}",file=sys.stderr); return 2
    return 0

def run(args):
    settings=load_settings(args.config);
    if args.minimum_confidence is None: args.minimum_confidence=settings["minimum_segmentation_confidence"]
    render_dir=Path(args.render_dir); out=Path(args.output_dir); out.mkdir(parents=True,exist_ok=True)
    views=[parse_pair(x,"--view") for x in args.view]; weights=dict((k,float(v)) for k,v in (parse_pair(x,"--weight") for x in args.weight))
    candidates=sorted([*render_dir.glob("ortho_*.png"),*render_dir.glob("persp_*.png")])
    if not candidates: raise RuntimeError(f"No render candidates in {render_dir}")
    meta_path=render_dir/"views.json"; meta=json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    candidates=listed_only(candidates,meta)
    if not candidates: raise RuntimeError(f"No render listed in views.json exists in {render_dir}")
    names=[name for name,_ in views]
    for name in names:
        if not name or name in (".","..") or "/" in name or "\\" in name or names.count(name)>1:
            raise ValueError(f"Invalid or repeated view name: {name!r}")
    all_rows=[]; best_by_view=[]; skipped=set()
    for name,ref_path_s in views:
        ref_path=Path(ref_path_s)
        if not ref_path.is_file(): raise FileNotFoundError(f"Reference for '{name}' not found: {ref_path}")
        raw,seg=segment_foreground(load_image(ref_path)); ref=normalize_mask(raw)
        rows=[]; masks={}; raws={}; segs={}
        for candidate in candidates:
            try:
                model_raw,model_seg=segment_foreground(load_image(candidate)); model=normalize_mask(model_raw)
            except (OSError,ValueError):
                skipped.add(candidate.name); continue
            raws[candidate.name]=model_raw; segs[candidate.name]=model_seg
            metrics=compare_masks(ref,model,settings); info=read_candidate_info(candidate.name,meta)
            row={"view":name,"reference":str(ref_path.resolve()),"file":candidate.name,
                 "projection":info.get("projection","unknown"),"azimuth_deg":info.get("azimuth_deg"),
                 "elevation_deg":info.get("elevation_deg"),"weight":weights.get(name,1.0),
                 "reference_segmentation_confidence":seg.get("confidence",0),
                 "model_segmentation_confidence":model_seg.get("confidence",0),**metrics}
            rows.append(row); masks[candidate.name]=model
        if not rows: raise ValueError("Every candidate render is empty or unreadable")
        rows.sort(key=lambda x:x["similarity_score"],reverse=True)
        best={**rows[0],**evaluate(rows[0],raw,seg,raws[rows[0]["file"]],segs[rows[0]["file"]],
              rows[0]["projection"],len(rows),len(skipped),args.same_framing,settings)}
        view_out=out/name; view_out.mkdir(parents=True,exist_ok=True)
        save_visuals(ref,masks[best["file"]],view_out,"best")
        best_by_view.append(best); all_rows.extend(rows)
    total_weight=sum(max(0,x["weight"]) for x in best_by_view)
    if total_weight<=0: raise ValueError("At least one reference view must have a positive weight")
    aggregate=sum(x["similarity_score"]*max(0,x["weight"]) for x in best_by_view)/total_weight
    low_conf=[x["view"] for x in best_by_view if x["reference_segmentation_confidence"]<args.minimum_confidence or x["model_segmentation_confidence"]<args.minimum_confidence]
    duplicate_map={}
    for x in best_by_view: duplicate_map.setdefault(x["file"],[]).append(x["view"])
    duplicates=[v for v in duplicate_map.values() if len(v)>1]
    decision=max((x["decision"] for x in best_by_view),key=RANK.get)
    if duplicates and decision=="GREEN": decision="AMBER"
    reasons=[f"{x['view']}: {r}" for x in best_by_view for r in x["blocking_reasons"]]
    if duplicates: reasons.append("BELİRSİZ: aynı render birden fazla referansla eşleşti.")
    report={"schema_version":2,"score_formula":SCORE_FORMULA,"decision":decision,"blocking_reasons":reasons,"round":render_dir.name,"view_count":len(best_by_view),
      "aggregate_similarity_score":aggregate,"views":best_by_view,"low_confidence_views":low_conf,
      "same_render_selected_for_multiple_views":duplicates,
      "warnings":reasons+([f"Low segmentation confidence: {', '.join(low_conf)}"] if low_conf else []) +
        (["The same render matched multiple named references; verify camera/view identity and reference framing."] if duplicates else [])}
    (out/"multiview_report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    with (out/"multiview_candidates.csv").open("w",newline="",encoding="utf-8") as f:
        fields=["view","reference","file","projection","azimuth_deg","elevation_deg","weight","similarity_score","legacy_similarity_score","iou","dice","contour_f1","pixel_disagreement","chamfer_distance_px","hausdorff95_px","bbox_aspect_similarity","foreground_area_ratio","centroid_distance_normalized","reference_segmentation_confidence","model_segmentation_confidence"]
        writer=csv.DictWriter(f,fieldnames=fields); writer.writeheader(); writer.writerows({k: row.get(k) for k in fields} for row in all_rows)
    md=["# Kör Hoca — Multi-view report","",f"## Karar: {decision}","",*[f"- {r}" for r in reasons],"",f"- Referans görünüş sayısı: {len(best_by_view)}",f"- Ağırlıklı yakınlık: **{aggregate:.1f}/100**","","| Görünüş | En iyi render | Projeksiyon | Karar | Yakınlık | IoU | Chamfer px |","|---|---|---|---|---:|---:|---:|"]
    for x in best_by_view: md.append(f"| {x['view']} | `{x['file']}` | {x['projection']} | {x['decision']} | {x['similarity_score']:.1f} | {x['iou']:.3f} | {x['chamfer_distance_px']:.2f} |")
    if report["warnings"]: md += ["","## Uyarılar",*[f"- {w}" for w in report["warnings"]]]
    (out/"summary.md").write_text("\n".join(md)+"\n",encoding="utf-8")
    print(json.dumps({"aggregate_similarity_score":round(aggregate,2),"report":str((out/"multiview_report.json").resolve())},ensure_ascii=False))
if __name__=="__main__": raise SystemExit(main())
