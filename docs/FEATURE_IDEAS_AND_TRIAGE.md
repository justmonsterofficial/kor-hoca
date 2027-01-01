# Kör Hoca — 25 özellik fikri ve eleme tablosu

Değerlendirme ölçütleri: **kullanıcıya gerçek fayda**, **mevcut Blender/Claude iş akışıyla uyum**, **kanıtlanabilir çıktı**, **uygulama ve bakım maliyeti**. “Eklenmedi” kararı özelliğin kötü olduğu anlamına gelmez; v3 kapsamına uygun olmadığı anlamına gelir.

| # | Özellik fikri | Karar | Gerekçe |
|---:|---|---|---|
| 1 | Birden fazla referans açısını tek denetimde karşılaştırma | **EKLENDİ** | Tek fotoğrafın görünmeyen yüzeyler hakkındaki belirsizliğini azaltır; ağırlıklı görünüş puanı üretir. |
| 2 | IoU, Dice ve Kontur F1'e ek Chamfer / Hausdorff-95 | **EKLENDİ** | Sadece kesişim puanı değil, konturların kaç piksel saptığını da gösterir. |
| 3 | Siluet bbox oranı, alan oranı ve merkez kayması | **EKLENDİ** | Büyük oran ve konum farklılıklarını daha anlaşılır raporlar. |
| 4 | Blender mesh sağlık taraması | **EKLENDİ** | Non-manifold, boundary, loose ve degenerate öğeleri ölçer; görsel benzerlikten ayrı teknik kontrol sağlar. |
| 5 | Revizyon puanında gerileme alarmı | **EKLENDİ** | Önceki turdan belirlenen eşikten fazla düşüş varsa hata koduyla bildirir. |
| 6 | Tek dosyalık çevrimdışı HTML raporu | **EKLENDİ** | Görsel kanıtları ve ölçümleri ekip içinde paylaşmayı kolaylaştırır; sunucu gerektirmez. |
| 7 | Ortam / bağımlılık / Blender ön kontrolü | **EKLENDİ** | Sorunu modelleme başlamadan tespit eder; hatalı “tamamlandı” raporlarını önler. |
| 8 | 48 kamera render'ı için kontakt sayfası | **EKLENDİ** | Claude ve insan denetçinin bütün açılara hızlıca bakmasını sağlar. |
| 9 | Proje bazlı JSON yapılandırma | **EKLENDİ** | Render çözünürlüğü, güven eşikleri ve iterasyon sayısını merkezileştirir. |
| 10 | Referans/render SHA-256 ve denetim manifesti | **EKLENDİ** | Raporun hangi dosyalarla üretildiğini sonradan doğrulamaya yardımcı olur. |
| 11 | İstenilen görünüşe göre kamera arama aralığı daraltma | **SONRAKİ SÜRÜM** | Kullanıcı dostu kamera eşleştirme UI'si ve referans yön metaverisi gerektirir. |
| 12 | Claude'un tanımladığı parça poligonlarına göre bölgesel skor | **SONRAKİ SÜRÜM** | Model tarafındaki parçaların da güvenilir biçimde eşlenmesi gerekir; yalnızca referans poligonu yeterli değildir. |
| 13 | Malzeme / renk / roughness karşılaştırması | **SONRAKİ SÜRÜM** | Işık, renk yönetimi, shader ve ekran görüntüsü farkları kontrol edilmeden yanıltıcı olabilir. |
| 14 | Simetri denetimi | **SONRAKİ SÜRÜM** | Her varlık simetrik değildir; simetri beklentisinin referanstan güvenle çıkarılması gerekir. |
| 15 | UV açılımı ve UV overlap denetimi | **SONRAKİ SÜRÜM** | Faydalı ama ayrı bir teknik kalite modülü ve asset türüne özel eşikler gerektirir. |
| 16 | Eksik texture / harici dosya denetimi | **SONRAKİ SÜRÜM** | Blender packed/external asset ve path çözümlemesi için ek test matrisi gerektirir. |
| 17 | Otomatik LOD ve polygon bütçesi önerisi | **SONRAKİ SÜRÜM** | Hedef platform ve asset sınıfı bilinmeden tek eşik kullanılamaz. |
| 18 | Rig / armature / ağırlık boyama denetimi | **SONRAKİ SÜRÜM** | Statik model doğrulamasından ayrı bir animasyon doğrulama hattıdır. |
| 19 | Turntable video ve kare kare görsel inceleme | **SONRAKİ SÜRÜM** | Dosya boyutu ve işleme süresini artırır; ilk sürüm için zorunlu değil. |
| 20 | Bilinen ölçü ile gerçek dünya ölçeği kalibrasyonu | **SONRAKİ SÜRÜM** | Referansta güvenilir ölçü/ölçek çıpası yoksa fiziksel boyut çıkarılamaz. |
| 21 | 3D scan / point cloud ile geometri uzaklığı | **SONRAKİ SÜRÜM** | Gerçek 3D ground-truth olduğunda çok faydalı; sıradan fotoğraf için uygulanamaz. |
| 22 | Otomatik derinlik tahmini ile tek fotoğraftan hacim çıkarma | **ELENDİ** | Tahminî derinlik, gerçek geometri kanıtı değildir; aşırı güven ve yanlış revizyon üretme riski taşır. |
| 23 | Denetçi ajanın modeli doğrudan otomatik düzeltmesi | **ELENDİ** | Bağımsız denetçi rolünü bozar; ana ajanın revizyon sorumluluğu korunmalı. |
| 24 | Otomatik remesh / retopology / mesh temizleme | **ELENDİ** | Yıkıcı değişiklik riski taşır; orijinal geometrinin kaybına neden olabilir. |
| 25 | Web dashboard ve buluta model yükleme | **ELENDİ** | Yerel/offline kullanım için gereksiz; gizlilik ve barındırma yükü getirir. |

## v3 kapsam kararı

**10 özellik hemen eklendi.** 11 özellik ayrı modül veya daha fazla kanıt gerektirdiği için sonraki sürüme bırakıldı. 4 özellik ise mevcut denetçi rolüyle çeliştiği veya kanıtsız/yıkıcı otomasyon riski taşıdığı için elendi.

Kör Hoca'nın ana prensibi: önce doğru ölç, sonra yorumla; emin olmadığın yerde revizyon emri verme.
