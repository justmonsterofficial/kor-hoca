# Kör Hoca puanlama rehberi

## A. Makine destekli siluet puanı

`compare_views.py` her kamera/projeksiyon adayı için şu metrikleri üretir:
- IoU: maskelerin kesişiminin birleşime oranı.
- Dice: iki maske arasındaki örtüşme katsayısı.
- Contour F1: tolerans mesafesi içindeki kontur eşleşmesi.
- Yakınlık: `100 × (0.40 × IoU + 0.35 × Contour F1 + 0.25 × max(0, 1 − Chamfer/40px))`. Dice, IoU'nun fonksiyonu olduğu için puana girmez.
- `legacy_similarity_score`: eski `0.60 IoU + 0.25 Dice + 0.15 F1` formülü; yalnızca v2 raporlarıyla kıyas için.

Şekil metrikleri maskeleri kırpıp normalize eder. Ölçek ve konum `frame_metrics` içindedir. En iyi görünüş yeni puanla seçilir.

### Karar eşikleri (varsayılan, henüz gerçek veriyle kalibre edilmedi)

| Metrik | Uyarı | Kritik |
|---|---|---|
| Kontur F1 | < 0.50 | < 0.20 |
| Chamfer px | > 6 | > 20 |
| Hausdorff-95 px | > 16 | > 50 |
| IoU | < 0.85 | < 0.50 |
| BBox oran benzerliği | < 0.90 | < 0.65 |

RED: en az iki farklı kritik aile (kontur, mesafe, alan, oran) ve güvenilir kanıt (segmentasyon ≥ 0.65, kamera biliniyor, en az 8 aday). Aksi halde tetiklenen her şey AMBER'dir.

## B. Görsel uzman değerlendirmesi

| Boyut | Ağırlık |
|---|---:|
| Siluet ve genel oran | 30 |
| Ana geometri | 25 |
| Parça yerleşimi | 15 |
| İkincil detaylar | 10 |
| Malzeme ve renk | 10 |
| Kamera ve sunum | 10 |

Her boyuta 0–5 arası puan verilebilir. Görünmeyen alan puanlanmaz; toplam, yalnızca değerlendirilebilir kanıt üzerinden normalize edilir.

## C. Öncelik ve karar

- P0: ana siluet / temel kütle hatası.
- P1: büyük geometri veya yerleşim hatası.
- P2: ikincil parça / materyal farkı.
- P3: küçük detay farkı.

P0 varsa toplam skor ne olursa olsun RED. P0 yok ama önemli fark/kanıt belirsizliği varsa AMBER. GREEN yalnızca karşılaştırılabilir görünüşte P0/P1 yoksa verilir.

Segmentasyon güveni düşükse puanı kesin kabul etme. Kamera, perspektif, ışık, nesne kapsamı veya arka plan hatası varsa önce kanıtı düzelt; modele yanlış revizyon yaptırma.
