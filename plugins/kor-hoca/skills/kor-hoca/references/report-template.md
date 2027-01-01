# KÖR HOCA — Bağımsız Denetim Raporu

- Proje / varlık:
- Referans:
- Blender dosyası:
- Tur:
- Denetlenen nesneler:
- Referans parça haritası: `parts_overlay.png`
- En iyi otomatik kamera:
- Projeksiyon: ORTHO / PERSP
- Azimut / elevasyon:

## Genel karar

**RED / AMBER / GREEN** (güven: high / medium / low)

- Engelleyen gerekçeler (`blocking_reasons`):
- Tetiklenen eşikler:

## Şekil metrikleri (normalize siluet)

| Metrik | Sonuç | Açıklama |
|---|---:|---|
| Yakınlık | /100 | Normalize edilmiş 2D siluet skoru |
| IoU | | Kesişim / birleşim |
| Dice | | İki maske örtüşmesi |
| Kontur F1 | | Kontur yakınlığı |
| Segmentasyon güveni | | Maske kalitesi göstergesi |

## Kare (frame) metrikleri

- Mod: diagnostic / evaluated
- Ölçek oranı / merkez farkı / kare IoU:

## Bulgular

| ID | Öncelik | Parça / görünüş | Referans | Model | Önerilen düzeltme | Güven |
|---|---|---|---|---|---|---|
| KH-01 | P0–P3 | | | | | Yüksek/Orta/Düşük |

## Görsel kanıt

- `best_overlay.png`:
- `best_heatmap.png`:
- `best_side_by_side.png`:
- `candidate_scores.csv`:

## Önceki tura göre fark

- Önceki skor:
- Mevcut skor:
- Puan değişimi:
- Aynı kamera siluet değişimi:
- Kapanan bulgular:
- Devam eden bulgular:
- Yeni bulgular:
- `revision_delta.png`:

## İlerleme

- `progress.svg`:
- `progress.md`:
- Genel eğilim: İyileşiyor / Sabit / Geriliyor

## Belirsizlikler ve sınırlar

- Tek referansta görünmeyen yüzeyler:
- Segmentasyon güveni düşük bölgeler:
- Kamera/ışık/kadraj kaynaklı belirsizlikler:
- Görsel analizle doğrulanamayan teknik hususlar:

## Ana ajana verilecek düzeltme görevleri

| # | Görev | Kanıt dosyası | Görünüş / bölge | Metrik | Güven | Doğrulama testi |
|---|---|---|---|---|---|---|
| 1 | | | | | | |

**Kabul:** P0 yok / P1 yok / karşılaştırılabilir görünüş / belirsizlikler raporlandı.
