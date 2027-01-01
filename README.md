# KÖR HOCA — Claude Code eklentisi

[![tests](https://github.com/justmonsterofficial/kor-hoca/actions/workflows/tests.yml/badge.svg)](https://github.com/justmonsterofficial/kor-hoca/actions/workflows/tests.yml) ![MIT](https://img.shields.io/badge/license-MIT-blue)

*Independent, read-only visual QA for Blender models in Claude Code.*

**Bağımsız Blender model denetçisi.** Ana Claude ajanı modeli üretir; Kör Hoca alt ajanı referansa göre kanıtları inceler, farkları raporlar ve ana ajana kontrollü düzeltme görevleri verir.

> Kör Hoca Rizelidir: teknik raporu ciddi, arada bir cümlesi nüktelidir. Ula uşağum, mesh'i ölçmeden hüküm vermeyelim.

![Referans, hatalı model ve fark haritası](docs/images/demo.png)

## Kurulum

![4 adımda kurulum](docs/images/kurulum.png)

### 1. Gereksinimler

- [Claude Code](https://code.claude.com/docs) (plugin desteği olan güncel sürüm)
- [Blender](https://www.blender.org/download/) (4.0.2, 4.5 LTS ve 5.3 ile Linux'ta denendi). `blender` komutu PATH'te olmalı.
- Python 3.9+ ve iki paket:

```bash
python -m pip install numpy opencv-python-headless
```

macOS/Linux'ta `python` yoksa `python3` kullanın. "externally-managed-environment" hatasında sanal ortam açın:

```bash
python3 -m venv ~/.kor-hoca-venv
source ~/.kor-hoca-venv/bin/activate
python -m pip install numpy opencv-python-headless
```

Sonra `claude` komutunu aynı terminalden başlatın.

### 2. Eklentiyi kur

Claude Code içinde:

```text
/plugin marketplace add justmonsterofficial/kor-hoca
/plugin install kor-hoca@kor-hoca-marketplace
/reload-plugins
```

### 3. Çalıştır

Referans görselini proje klasörüne koyun:

```text
/kor-hoca:kor-hoca references/front.png
```

Güncellemek için `/plugin marketplace update kor-hoca-marketplace`, kaldırmak için `/plugin uninstall kor-hoca@kor-hoca-marketplace`.

### Sorun giderme

| Belirti | Çözüm |
|---|---|
| `blender` bulunamadı | Blender klasörünü PATH'e ekleyin veya Claude'a tam yolunu verin. |
| `No module named cv2` | 1. adımdaki paketleri Claude'un kullandığı Python'a kurun. |
| Karar AMBER çıkıyor | Rapordaki gerekçeleri okuyun; şüphede bilinçli olarak GREEN verilmez. |
| Arka plan karışık, maske bozuk | `--reference-mask mask.png` ile elle maske verin. |

## claude.ai ve mobil uygulamada

1. Tarayıcıda **claude.ai/plugins** sayfasını açın.
2. **Ekle → Marketplace ekle** deyip `justmonsterofficial/kor-hoca` yazın, **kor-hoca** eklentisini kurun.
3. Ayarlarda kod çalıştırma (Code execution) açık olsun.
4. Sohbete referans görselini ve `.glb` modelini yükleyip "Kör Hoca ile denetle" yazın.

Android uygulamasında Eklentiler sayfası yoktur; kurulumu tarayıcıdan yapın.

| | Claude Code | claude.ai sohbeti |
|---|---|---|
| Ölçümler ve karar motoru | Aynı script'ler | Aynı script'ler |
| `blind-hoca` bağımsız alt ajanı | Var | Yok, öz denetim yapılır |
| Blender | Bilgisayarınızdaki | Sohbet ortamına kurulur (ağ ayarına bağlı, daha yavaş olabilir) |

## Özellikler

- Tek veya çoklu referans görünüşüyle denetim.
- Ortografik/perspektif kamera adayları arasından siluet eşleştirmesi.
- IoU, Dice, Kontur F1, Chamfer, Hausdorff-95, bbox oranı, alan ve merkez farkı.
- Puandan bağımsız GREEN/AMBER/RED kararı; şekil ve kare (ölçek/konum) metrikleri ayrı.
- GLB/GLTF girdisi.
- Fark overlay'i, ısı haritası, aday kontakt tablosu ve HTML rapor.
- Blender mesh sağlık raporu: non-manifold/boundary edge, loose geometry, degenerate face, ölçüler, materyal slotları ve polygon sayıları.
- Revizyon gerilemesi uyarısı ve çok turlu ilerleme grafiği.
- Proje ayar dosyası, ortam ön kontrolü ve SHA-256 dosya manifesti.

## Kamera adayları

Model 48 açıdan render edilir ve referansa en yakın görünüş seçilir:

![Kamera adayları](docs/images/kamera-adaylari.png)

## Kullanım örnekleri

Tek referans:

```text
/kor-hoca:kor-hoca references/front.png
```

Birden fazla görünüş:

```text
/kor-hoca:kor-hoca --view front=references/front.png --view side=references/side.png --view back=references/back.png
```

Sadece denetim:

```text
/kor-hoca:kor-hoca references/front.png --audit-only
```

Makine denetimi (Blender arka plan modu):

```bash
blender -b asset.blend --python plugins/kor-hoca/skills/kor-hoca/scripts/mesh_audit.py -- --output mesh-audit.json
```

## Bilimsel/teknik sınırlar

- Tek bir 2D referans, görünmeyen yüzeylerin 3D biçimini kanıtlamaz.
- Siluet karşılaştırması nesneyi normalize ederek ölçek ve kadraj farkını azaltır; mutlak dünya ölçeğini / global sahne konumunu puanlamaz. Sonuç kamera ve segmentasyon kalitesine bağlıdır.
- Çoklu referans daha güçlü kanıt sağlar, ancak farklı fotoğraflar farklı lens/ışık/ölçek taşıyabilir.
- Mesh sağlık denetimi, artistik kaliteyi veya oyun motoru performansını tek başına ölçmez.
- Kör Hoca otomatik düzeltme yapmaz. Denetçi salt okunur; geometriyi ana ajan değiştirir.

## Geliştirme

```bash
claude --plugin-dir ./plugins/kor-hoca
python -m unittest discover -s plugins/kor-hoca/tests -v
claude plugin validate .
```

Blender yoksa entegrasyon testleri `skipped` görünür.

## Katkı ve lisans

MIT (`LICENSE`). Katkı: `CONTRIBUTING.md`. Güvenlik: `SECURITY.md`. Mimari: `docs/ARCHITECTURE.md`.
