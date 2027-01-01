# Katkıda bulunma

Katkılar memnuniyetle karşılanır. Büyük değişiklikten önce bir Issue açıp kapsamı konuşun.

## Geliştirme

1. Depoyu fork edin ve feature branch açın.
2. Python 3.9+ ortamı kurun.
3. `python -m pip install -r plugins/kor-hoca/skills/kor-hoca/requirements.txt` çalıştırın.
4. `python -m unittest discover -s plugins/kor-hoca/tests -v` testlerini çalıştırın.
5. `python -m py_compile plugins/kor-hoca/skills/kor-hoca/scripts/*.py` ile sözdizimini kontrol edin.
6. Blender gerektiren değişiklikler için Blender sürümünü ve test adımlarını PR'da belirtin.

## Kod ilkeleri

- Denetçi ajan salt okunur kalmalıdır.
- Kullanıcı dosyalarının üzerine yazmayın; her tur yeni klasör/sürüm kullanın.
- Otomatik skorların sınırlamalarını belgeleyin.
- Düşük güvenli segmentasyondan otomatik geometri düzeltmesi tetiklemeyin.
- Harici servis/API gerektiren davranışları varsayılan olarak kapalı ve açıkça belgeli tutun.
- Her yeni metrik için eşit/benzer ve bozulmuş şekil testleri ekleyin.

## Pull request

PR açıklamasında amaç, davranış değişikliği, test çıktısı, Blender sürümü (varsa) ve örnek kanıt görsellerini belirtin. Referans görsellerinin kullanım hakkına sahip olduğunuzdan emin olun.
