"""Aggregate Kör Hoca round reports into CSV, SVG graph and Markdown history.

Example:
  python track_progress.py --reports round-01/analysis/report.json round-02/analysis/report.json \
    --output-dir kor-hoca/progress
"""
import sys
import argparse, csv, json
from pathlib import Path


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def main():
    for stream in (sys.stdout, sys.stderr):
        getattr(stream, "reconfigure", lambda **_: None)(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", nargs="+", required=True)
    ap.add_argument("--output-dir", required=True)
    args = ap.parse_args()
    rows = []
    loaded = [(Path(x), json.loads(Path(x).read_text(encoding="utf-8"))) for x in args.reports]
    # Mixed score formulas: plot the legacy score, which every report can provide.
    mixed = len({d.get("score_formula") for _, d in loaded}) > 1
    for p, data in loaded:
        m = data.get("best_metrics", {})
        if mixed and "legacy_similarity_score" in m:
            m = {**m, "similarity_score": m["legacy_similarity_score"]}
        rows.append({"round": data.get("round", p.parent.name),
                     "created_utc": data.get("created_utc", ""),
                     "similarity_score": float(m.get("similarity_score", 0)),
                     "iou": float(m.get("iou", 0)),
                     "dice": float(m.get("dice", 0)),
                     "contour_f1": float(m.get("contour_f1", 0)),
                     "selected_render": data.get("selected_render_name", ""),
                     "chamfer_distance_px": float(m.get("chamfer_distance_px", 0) or 0),
                     "bbox_aspect_similarity": float(m.get("bbox_aspect_similarity", 0) or 0)})
    out = Path(args.output_dir); out.mkdir(parents=True, exist_ok=True)
    with (out / "progress.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader(); writer.writerows(rows)

    width, height, left, right, top, bottom = 900, 440, 75, 35, 45, 70
    plot_w, plot_h = width - left - right, height - top - bottom
    def xy(i, val):
        x = left + (plot_w * (i / max(1, len(rows) - 1)))
        y = top + plot_h * (1 - max(0, min(100, val)) / 100)
        return x, y
    pts = [xy(i, r["similarity_score"]) for i, r in enumerate(rows)]
    poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
           '<rect width="100%" height="100%" fill="#ffffff"/>',
           '<text x="75" y="25" font-family="Arial" font-size="18" fill="#222">Kör Hoca — Referans Yakınlığı</text>']
    for tick in range(0, 101, 20):
        y = top + plot_h * (1 - tick / 100)
        svg.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#dddddd"/>')
        svg.append(f'<text x="{left-12}" y="{y+4:.1f}" text-anchor="end" font-family="Arial" font-size="12" fill="#555">{tick}</text>')
    svg.append(f'<polyline points="{poly}" fill="none" stroke="#2463a6" stroke-width="3"/>')
    for i, r in enumerate(rows):
        x, y = pts[i]
        svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" fill="#2463a6"/>')
        svg.append(f'<text x="{x:.1f}" y="{y-12:.1f}" text-anchor="middle" font-family="Arial" font-size="12" fill="#222">{r["similarity_score"]:.1f}</text>')
        svg.append(f'<text x="{x:.1f}" y="{height-35}" text-anchor="middle" font-family="Arial" font-size="11" fill="#444">{esc(r["round"])}</text>')
    svg.append('</svg>')
    (out / "progress.svg").write_text("\n".join(svg), encoding="utf-8")

    first, last = rows[0], rows[-1]
    change = last["similarity_score"] - first["similarity_score"]
    md = ["# Kör Hoca — İlerleme Raporu", "", f"- Denetlenen tur: {len(rows)}",
          f"- İlk tur: {first['similarity_score']:.1f}/100", f"- Son tur: {last['similarity_score']:.1f}/100",
          f"- Toplam değişim: {change:+.1f} puan", "", "| Tur | Yakınlık | IoU | Dice | Kontur F1 | Chamfer px | BBox oranı | Seçilen görünüş |",
          "|---|---:|---:|---:|---:|---:|---:|---|"]
    for r in rows:
        md.append(f"| {r['round']} | {r['similarity_score']:.1f} | {r['iou']:.3f} | {r['dice']:.3f} | {r['contour_f1']:.3f} | {r['chamfer_distance_px']:.2f} | {r['bbox_aspect_similarity']:.3f} | {r['selected_render']} |")
    md += ["", "Grafik: `progress.svg`", "Veri: `progress.csv`", "",
           "Not: Puanlar normalize edilmiş siluet benzerliğini izler; malzeme, görünmeyen yüzeyler ve topoloji için tek başına kabul ölçütü değildir."]
    if mixed:
        md.append("Uyarı: raporlar farklı puan formülleri kullanıyor; tüm turlar eski (IoU/Dice) formülle karşılaştırıldı.")
    (out / "progress.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"KOR_HOCA_PROGRESS_OK: {(out / 'progress.md').resolve()}")

if __name__ == "__main__":
    main()
