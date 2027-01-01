# Manuel kabul testi: kale referansı / şehir merkezi modeli

Durum: **ÇALIŞTIRILMADI** (kullanıcının görseli ve GLB'si bu depoya ve geliştirme ortamına dahil değil). Dosyaları depoya eklemeyin.

```bash
blender -b --factory-startup --python-exit-code 1 --python skills/kor-hoca/scripts/capture_views.py -- --input unrelated_model.glb --output-dir round-01
python skills/kor-hoca/scripts/compare_views.py --reference kale.png --render-dir round-01 --output-dir round-01/analysis
```

Beklenen: `decision` AMBER veya RED, asla GREEN değil; Kontur F1 uyarısı raporun üstünde; `reference_mask.png` gözle doğrulanmış.
