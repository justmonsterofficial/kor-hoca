# Changelog

## 3.2.0 — 2027-01-01

- claude.ai sohbeti desteği: script'ler, ayar dosyası ve bağımlılıklar skill klasörüne taşındı (`plugins/kor-hoca/skills/kor-hoca/`).
- Alt ajan olmayan ortam için etiketli öz denetim akışı.
- CI: Python 3.9 için Ubuntu 24.04 çalıştırıcısı.

## 3.1.1 — 2027-01-01

### Düzeltilen
- 16-bit PNG referansında çökme.
- Türkçe karakterli yollar / eski Windows konsol kodlamasında hata.
- `--view` yanlış yazıldığında traceback; görünüş adıyla çıktı klasörü dışına yazma.
- Yapılandırmada yanlış yazılan eşik adı sessizce yok sayılıyordu.
- Aynı klasörde kalan eski render'lar aday sayılıyordu.
- Çoklu görünüş, yapılandırmadaki segmentasyon güven eşiğini kullanmıyordu.

### Eklenen
- Resimli kurulum, eklenti ikonu, Windows CI işi, `test_robustness.py`.

## 3.1.0 — 2027-01-01

### Değişen (geçiş notları)
- `report.json` şema 2 → 3, `multiview_report.json` 1 → 2. Eski alanlar korunur; `shape_metrics`, `frame_metrics`, `decision`, `confidence`, `blocking_reasons`, `thresholds_triggered`, `score_formula`, `render_info` eklendi.
- `similarity_score` yeni formülle hesaplanır; eski değer `legacy_similarity_score`. Gerileme ve ilerleme araçları formüller karışınca eski puanı kıyaslar.
- `foreground_area_ratio` ve `centroid_distance_normalized` kırpma sonrası değerlerdir (kullanımdan kalkıyor); `frame_metrics` kullanın.
- Yapılandırma `schema_version` 1 → 2: `comparison.score_weights` artık `iou`, `contour_f1`, `boundary`; yeni `decision` bölümü.
- Kamera kadrajı sınırlayıcı küreye göre: render'larda nesne eskisinden küçük görünür ama kırpılmaz.

### Eklenen
- GLB/GLTF `--input`, gerçek Blender entegrasyon testleri, karar motoru.

### Düzeltilen
- Çapraz açılarda ortografik kırpılma; denoiser'sız Blender derlemelerinde Cycles hatası; boş/bozuk görselde traceback.

## 3.0.0 — 2027-01-01

- Çoklu referans görünüş denetimi.
- Chamfer, Hausdorff-95, bbox oranı, alan oranı ve centroid farkı metrikleri.
- Blender mesh sağlık denetimi.
- Revizyon gerileme alarmı.
- Çevrimdışı HTML raporu, ortam doktoru ve kamera kontakt sayfası.
- JSON proje ayarları ve SHA-256 kaynak izi.
- GitHub marketplace ve açık kaynak depo dosyaları.

## 2.0.0

- Geometrik parça haritası, çok açılı render, siluet karşılaştırması, fark görselleri ve gelişim raporu.

## 1.0.0

- Bağımsız Kör Hoca ajanı ve temel Blender denetim akışı.
