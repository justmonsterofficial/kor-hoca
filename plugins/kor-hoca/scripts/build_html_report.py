"""Create a dependency-free HTML report from report.json and its nearby visual artifacts."""
import sys
import argparse,base64,html,json,mimetypes,os
from pathlib import Path

def main():
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="replace")
    ap=argparse.ArgumentParser(); ap.add_argument("--report",required=True); ap.add_argument("--output",required=True)
    a=ap.parse_args(); rp=Path(a.report).resolve(); data=json.loads(rp.read_text(encoding="utf-8")); out=Path(a.output).resolve(); out.parent.mkdir(parents=True,exist_ok=True)
    metrics=data.get("best_metrics",{}); images=data.get("visuals",{})
    def data_uri(p):
        if not p:return None
        q=Path(p); q=q if q.is_absolute() else (rp.parent/q)
        if not q.is_file(): return None
        mime=mimetypes.guess_type(q.name)[0] or "application/octet-stream"
        encoded=base64.b64encode(q.read_bytes()).decode("ascii")
        return f"data:{mime};base64,{encoded}"
    cards=[]
    for key,label in (("overlay","Fark haritası"),("heatmap","Isı haritası"),("side_by_side","Yan yana karşılaştırma")):
        src=data_uri(images.get(key))
        if src: cards.append(f'<figure><figcaption>{label}</figcaption><a href="{src}"><img loading="lazy" src="{src}" alt="{label}"></a></figure>')
    vals=[("Yakınlık",f"{metrics.get('similarity_score',0):.1f}/100"),("IoU",f"{metrics.get('iou',0):.3f}"),("Dice",f"{metrics.get('dice',0):.3f}"),("Kontur F1",f"{metrics.get('contour_f1',0):.3f}"),("Chamfer",f"{metrics.get('chamfer_distance_px',0):.2f} px"),("Hausdorff-95",f"{metrics.get('hausdorff95_px',0):.2f} px")]
    decision=data.get("decision")
    banner=(f'<div class="decision d-{html.escape(str(decision))}">Karar: <strong>{html.escape(str(decision))}</strong> · güven: {html.escape(str(data.get("confidence","?")))} · yalnızca 2D siluet</div>'
            if decision else '<div class="decision">Karar yok (eski şema raporu).</div>')
    frame=data.get("frame_metrics")
    frame_html=""
    if frame:
        note="tanısal, karara etki etmez" if frame.get("mode")=="diagnostic" else "karara dahil"
        items=(("Ölçek oranı",frame["frame_scale_ratio"]),("Merkez farkı",frame["frame_centroid_distance"]),("Kare IoU",frame["frame_iou"]))
        frame_html=f'<h2>Kare (frame) metrikleri</h2><p class="muted">{note}</p><section class="metrics">'+"".join(f'<div class="metric"><span>{k}</span><strong>{v:.3f}</strong></div>' for k,v in items)+'</section>'
    table="".join(f'<div class="metric"><span>{html.escape(k)}</span><strong>{html.escape(v)}</strong></div>' for k,v in vals)
    warnings="".join(f'<li>{html.escape(str(w))}</li>' for w in data.get("warnings",[])) or '<li>Kaydedilmiş uyarı yok.</li>'
    best=html.escape(str(data.get("selected_render_name","unknown"))); round_name=html.escape(str(data.get("round","unknown")))
    doc=f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Kör Hoca — {round_name}</title><style>
    body{{font:16px system-ui,sans-serif;margin:0;background:#101820;color:#edf2f7}}main{{max-width:1100px;margin:auto;padding:28px}}h1{{margin-bottom:4px}}.muted{{color:#aab8c5}}.metrics{{display:grid;grid-template-columns:repeat(auto-fit,minmax(145px,1fr));gap:12px;margin:24px 0}}.metric,figure{{background:#1c2a36;border:1px solid #33485a;border-radius:12px;padding:14px}}.metric span{{display:block;color:#aab8c5;font-size:13px}}.metric strong{{display:block;font-size:24px;margin-top:5px}}.visuals{{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px}}figure{{margin:0}}figcaption{{margin-bottom:10px}}img{{width:100%;height:auto;border-radius:7px;background:#fff}}li{{margin:8px 0}}code{{color:#9ed3ff}}.decision{{margin-top:18px;padding:14px;border-radius:12px;border:2px solid #33485a;font-size:20px}}.d-GREEN{{border-color:#3fae5a}}.d-AMBER{{border-color:#e6a817}}.d-RED{{border-color:#e5484d}}</style></head><body><main><h1>KÖR HOCA</h1><div class="muted">Denetim: {round_name} · En iyi render: <code>{best}</code></div>{banner}<h2>Uyarılar</h2><ul>{warnings}</ul><h2>Şekil metrikleri</h2><section class="metrics">{table}</section>{frame_html}<h2>Görsel kanıt</h2><section class="visuals">{''.join(cards)}</section><p class="muted">Bu rapor görünür 2D benzerliği ve sunulan kanıtı özetler; fiziksel ölçü doğruluğu veya görünmeyen 3D yüzeyleri kanıtlamaz.</p></main></body></html>"""
    out.write_text(doc,encoding="utf-8"); print(f"KOR_HOCA_HTML_OK: {out}")
if __name__=="__main__": main()
