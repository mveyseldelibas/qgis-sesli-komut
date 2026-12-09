# QGIS Sesli Komut (Türkçe)

QGIS'i Türkçe konuşarak ya da yazarak yönetmek için bir eklenti ve yerel ses hizmeti. İnternet gerekmez: konuşma tanıma bilgisayarda (faster-whisper, CPU) çalışır, komutlar QGIS'in içinde çözülür.

```
mikrofon -> ses_hizmeti.py (faster-whisper) --yazı--> 127.0.0.1:47613 -> QGIS "Sesli Komut" eklentisi
                                                                         komut.py (çözümleme) -> yurut.py (QGIS API)
```

Eklentinin paneline komut yazıp Enter'a basmak da aynı işi yapar. Klavyeyle ya da tek tuşla tam kullanılabilir.

## Desteklenen komutlar (ilk sürüm)

| Eylem | Örnek |
|---|---|
| Katmanı göster / gizle | "yolları gizle", "binalar katmanını aktifleştir" |
| Katmana yakınlaş | "mahalle sınırlarına yakınlaş" |
| Yakınlaştır / uzaklaştır / hepsini göster | "biraz yaklaş", "geri çek", "tüm katmanları göster" |
| Renk | "binaları kırmızı yap" |
| Saydamlık | "ağaçları yüzde elli saydam yap" |
| Etiket aç / kapat | "okulları ad alanıyla etiketle", "etiketleri kapat" |
| Öznitelikle seçim | "kat sayısı beşten büyük olan binaları seç", "türü lise olan okulları seç" |
| Seçimi temizle | "seçimi temizle" |
| Tampon | "okulların çevresine 500 metre tampon oluştur" (yerel UTM'de hesaplanır) |
| Ölçek | "ölçeği bire beş bin yap", "1/5000" |
| Kaydet | "haritayı PNG / PDF olarak kaydet" |

Anlaşılamayan ya da desteklenmeyen komutta **hiçbir işlem yapılmaz**, kullanıcıya sorulur. Yanlış bir işi sormadan yapmaktansa sormak tercih edildi.

Katman ve alan adları canlı projeden okunur. Türkçe ekler ("binaları", "okulların"), Türkçe harfsiz yazım ("kat sayisi") ve çok sözcüklü adın ilk sözcüğü ("mahalleleri" → "mahalle sınırları") tanınır. Sayılar rakamla ya da yazıyla verilebilir ("20 bin", "iki yüz elli", "bir buçuk kilometre").

## Ölçümler

**Yazılı komut çözümleme** (`olc_metin.py`):
- **Test seti:** 157 cümle. Bir dil modeline (gemma-4-31b) 23 tohum komutun her biri için 6 farklı söyleyiş yazdırıldı, ayrıca 25 belirsiz ya da kapsam dışı cümle eklendi.
- **Bölme:** her tohumun cümleleri sırayla geliştirme ve test yarılarına ayrıldı. Kurallar yalnız geliştirme yarısına bakılarak düzeltildi.

| | Doğru | Güvenli hata (sordu) | Tehlikeli hata (yanlış iş) |
|---|---|---|---|
| Test, düzeltmeden önce | %80,8 (63/78) | %11,5 | %7,7 |
| Test, geliştirme düzeltmelerinden sonra | **%87,2** (68/78) | %9,0 | **%3,8** (3/78) |

Test hatalarına bu ölçümden sonra bakıldı. Bu yüzden test seti artık kör değil. Sonraki sürüm yeni bir test setiyle ölçülmeli.

**QGIS'te uygulama** (`test_qgis.py`, başsız QGIS 4.2.3, bellek katmanları):
- 17 komutun 17'si beklenen etkiyi verdi: görünürlük, renk, saydamlık, etiket, seçim sayısı, 500 m tampon alanı (%2 içinde), ölçek, PNG ve PDF dosyası.
- Belirsiz komut işlem yapmadan reddedildi.

**Konuşmalı ölçüm** (`ses_olc.py`, sonuç `veri/ses_sonuc.jsonl`): test cümleleri seslen-tts ile 6 yetişkin ve yaşlı sesle seslendirildi, faster-whisper ile CPU'da yazıya çevrildi. Test yarısı (78 cümle):

| Giriş | Doğru | Güvenli hata | Tehlikeli hata | Süre / cümle |
|---|---|---|---|---|
| Yazılı metin | %87,2 | %9,0 | %3,8 | – |
| Ses → whisper small | %80,8 | %14,1 | %5,1 | ~1 sn |
| Ses → whisper medium + katman adı ipucu | %83,3 | %11,5 | %5,1 | ~5,5 sn |

- Konuşma tanıma yazılı metne göre 4–6 puan kaybettiriyor; kaybın çoğu "sordu" tarafına gidiyor.
- Katman adlarını ipucu olarak vermek bu sette fark yaratmadı.
- Sentetik ses temiz ve gürültüsüz; gerçek mikrofonda, gürültülü ortamda sonuç daha düşük olabilir.

## Kurulum

1. `sesli_komut/` klasörünü QGIS profilinin eklenti klasörüne kopyalayın (`%APPDATA%\QGIS\QGIS4\profiles\default\python\plugins\`). Sonra QGIS'te Eklentiler menüsünden "Sesli Komut"u etkinleştirin.
2. Ses için ayrı bir Python ortamı kurun:
   ```
   pip install faster-whisper sounddevice numpy
   python ses_hizmeti.py --model small
   ```
   Model ilk kullanımda bir kez iner (small yaklaşık 460 MB).

## Sınırlar

- Kural tabanlı çözümleyicidir; listede olmayan işler (çizim, birleştirme, geri alma) desteklenmez.
- Ses hizmeti ve eklenti arasındaki bağlantı yalnız 127.0.0.1'i kabul eder.
- QGIS arayüzünde, gerçek mikrofonla uçtan uca kullanıcı denemesi henüz yapılmadı.

## Dosyalar

- `sesli_komut/`: QGIS eklentisi (`komut.py` çözümleme, `yurut.py` QGIS işlemleri, `eklenti.py` panel ve yerel dinleyici).
- `ses_hizmeti.py`: mikrofon → yazı hizmeti.
- `olc_metin.py`, `ses_olc.py`, `test_qgis.py`: yukarıdaki ölçümler.
- `veri/`: test cümleleri (`test_komutlar.jsonl`), konuşmalı ölçümün yazıya dökümleri (`ses_sonuc.jsonl`) ve ölçüm özetleri. Test cümleleri bir kez dil modeliyle üretildi; üretim betiği özel bir API istemcisine bağlı olduğu için depoda yok. Sentetik ses dosyaları da boyutu nedeniyle konmadı; `ses_olc.py` onları yeniden üretir.

## Lisans

GPL-2.0-or-later (`LICENSE`). QGIS eklenti deposunun koşuluyla uyumlu olsun diye seçildi.

---

**English summary.** A QGIS plugin and a local speech service for Turkish voice/text map commands. The speech service runs offline (faster-whisper, CPU). Commands are parsed and executed inside QGIS. Unclear commands are never executed; the user is asked instead.

On a held-out, LLM-paraphrased Turkish test set the parser maps 87% of commands correctly, with 3.8% wrong actions. The headless QGIS check passes 17/17. License: GPL-2.0-or-later.
