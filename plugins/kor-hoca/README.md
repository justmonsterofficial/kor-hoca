# KÖR HOCA v3.2.0

Rizeli, mizahı hafif ama denetimi ciddi Blender referans kontrol ajanı. Ana modelleme ajanından ayrı çalışır; mesh'i değiştirmez.

## 3.1.0

- Script düzeyinde `GREEN / AMBER / RED` kararı, ayrı `shape_*` ve `frame_*` metrikleri.
- GLB/GLTF girdisi: `blender -b --factory-startup --python skills/kor-hoca/scripts/capture_views.py -- --input model.glb --output-dir round-01`
- Gerçek Blender testleri: `KOR_HOCA_BLENDER=/path/to/blender python -m unittest discover -s tests` (Blender yoksa `skipped`).

## 3.0.0

- Çoklu referans görünüşü için `compare_multiview.py`.
- Siluet metriklerine Chamfer, Hausdorff-95, bbox oranı, alan oranı ve centroid farkı.
- Blender içinde çalışan salt-okunur `mesh_audit.py`.
- `revision_guard.py` ile revizyon gerilemesi kontrolü.
- `build_html_report.py` ile görselleri içine gömülü, tek dosyalık çevrimdışı HTML raporu.
- `run_manifest.py` ile dosya SHA-256 ve ortam manifesti.
- `doctor.py` ile ortam ve bağımlılık kontrolü.
- `make_contact_sheet.py` ile render adaylarının kontakt sayfası.
- `kor-hoca.config.json` ile proje varsayılanları.
- Ana rapora referans ve seçilen render SHA-256 özeti.

Yapılandırma örneği: `kor-hoca.config.json`; JSON Schema: `schemas/kor-hoca.config.schema.json`.

## Kurulum

```text
/plugin marketplace add justmonsterofficial/kor-hoca
/plugin install kor-hoca@kor-hoca-marketplace
```

Resimli anlatım: https://github.com/justmonsterofficial/kor-hoca#kurulum

```bash
python -m pip install -r requirements.txt
```

Claude Code yerel test:

```bash
claude --plugin-dir ./plugins/kor-hoca
```

Plugin skill:

```text
/kor-hoca:kor-hoca references/front.png
```

## Komutlar

Ön kontrol:

```bash
python skills/kor-hoca/scripts/doctor.py --reference references/front.png --blend models/asset.blend
```

Çoklu görünüş karşılaştırma (önce `capture_views.py` ile render adayları üretilir):

```bash
python skills/kor-hoca/scripts/compare_multiview.py --render-dir kor-hoca/round-01 \
  --output-dir kor-hoca/round-01/multiview \
  --view front=references/front.png --view side=references/side.png --view back=references/back.png
```

Tüm kamera adaylarının kontakt sayfası:

```bash
python skills/kor-hoca/scripts/make_contact_sheet.py --render-dir kor-hoca/round-01 --output kor-hoca/round-01/contact-sheet.png
```

Blender mesh denetimi:

```bash
blender -b models/asset.blend --python skills/kor-hoca/scripts/mesh_audit.py -- --output kor-hoca/round-01/mesh-audit.json
```

Revizyon gerileme denetimi:

```bash
python skills/kor-hoca/scripts/revision_guard.py --previous round-01/analysis/report.json --current round-02/analysis/report.json --threshold 2
```

HTML raporu:

```bash
python skills/kor-hoca/scripts/build_html_report.py --report round-02/analysis/report.json --output round-02/analysis/index.html
```

İlerleme grafiği:

```bash
python skills/kor-hoca/scripts/track_progress.py --reports round-01/analysis/report.json round-02/analysis/report.json --output-dir kor-hoca/progress
```

## Kalite kararı

- RED: P0 var veya kritik P1 var.
- AMBER: P0 yok ancak P1/P2 veya düşük güvenli kanıt var.
- GREEN: Görülebilen referanslarda P0/P1 yok ve ana form yeterince yakın.

Siluet karşılaştırması nesne maskesini kadraja göre kırpar, ortalar ve sabit alana normalize eder; bu nedenle mutlak dünya ölçeğini ve sahne içindeki global konumu puanlamaz. Siluet puanı gerçek dünya ölçüsü, görünmeyen geometri veya topoloji doğrulaması değildir. Mesh audit de printable/manifold/engine-ready garantisi vermez.


Kaynak izi / run manifest:

```bash
python skills/kor-hoca/scripts/run_manifest.py --reference references/front.png --blend models/asset.blend --render-dir kor-hoca/round-01 --report kor-hoca/round-01/analysis/report.json --output kor-hoca/round-01/run-manifest.json
```
