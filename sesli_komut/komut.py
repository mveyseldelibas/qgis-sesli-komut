"""Türkçe harita komutu -> eylem sözlüğü. Saf Python (QGIS'in Python'unda da çalışır), dış bağımlılık yok.

    cozumle("binalar katmanını kırmızı yap", ["binalar", "yollar"])
    -> {"eylem": "renk", "katman": "binalar", "renk": "#e31a1c"}

Eylemler:
  goster / gizle            katman görünürlüğü
  yaklas                    katmana yakınlaş;  yakinlastir / uzaklastir: harita ölçeğini 2 kat değiştir
  tum_kapsam                bütün katmanlar görünsün
  renk                      tek renk sembol;   saydamlik: 0-100
  etiket_ac / etiket_kapat  isteğe bağlı alan
  sec                       öznitelikle seçim (alan, işleç, değer);  secimi_kaldir
  tampon                    mesafe (m) tamponu, yeni katman
  olcek                     1:N
  kaydet                    harita görüntüsü (png / pdf)
  bilinmiyor                anlaşılamadı -> eklenti kullanıcıya sorar (yanlış iş yapmaktansa sormak)
"""
from __future__ import annotations

import difflib
import re

RENK = {"kırmızı": "#e31a1c", "mavi": "#1f78b4", "yeşil": "#33a02c", "sarı": "#ffd92f", "turuncu": "#ff7f00",
        "mor": "#6a3d9a", "siyah": "#000000", "beyaz": "#ffffff", "gri": "#808080", "pembe": "#f781bf",
        "kahverengi": "#a65628", "lacivert": "#08306b", "turkuaz": "#17becf", "bordo": "#800026"}
BIRLER = {"sıfır": 0, "bir": 1, "iki": 2, "üç": 3, "dört": 4, "beş": 5, "altı": 6, "yedi": 7, "sekiz": 8, "dokuz": 9}
ONLAR = {"on": 10, "yirmi": 20, "otuz": 30, "kırk": 40, "elli": 50, "altmış": 60, "yetmiş": 70, "seksen": 80, "doksan": 90}
ISLEC = [("büyük eşit", ">="), ("küçük eşit", "<="), ("fazla", ">"), ("büyük", ">"), ("yüksek", ">"), ("üstünde", ">"),
         ("üzerinde", ">"), ("az", "<"), ("küçük", "<"), ("düşük", "<"), ("altında", "<"), ("eşit", "="), ("olan", "=")]


def kucult(s: str) -> str:
    return s.replace("İ", "i").replace("I", "ı").lower()


KATLA = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def katla(s: str) -> str:
    """ASCII'ye katla: tanıyıcı ya da alan adı Türkçe harf kullanmasa da eşleşsin (kat_sayisi ~ kat sayısı)."""
    return norm(s).replace("_", " ").translate(KATLA)


def norm(s: str) -> str:
    s = kucult(s)
    s = re.sub(r"[’'`´]", " ", s)            # binalar'ı -> binalar ı
    s = re.sub(r"[^\w%/.,:\s-]", " ", s)
    return " ".join(s.split())


EKLER = ("", "ten", "tan", "den", "dan", "e", "a", "ye", "ya", "de", "da", "te", "ta", "i", "ı", "u", "ü", "yi", "yı", "yu",
         "yü", "lik", "lık", "luk", "lük", "linci", "erli", "arlı", "er", "ar", "ün", "in", "ın", "un", "nin", "nın")
SAYI_SOZ = {**BIRLER, **ONLAR, "yüz": 100, "bin": 1000, "milyon": 1_000_000, "buçuk": 0.5}


def sayi_sozu(w: str):
    """'beşten' -> 'beş', 'yüzde' değil (yüzde ayrıca işlenir); sayı sözü değilse None"""
    if w == "yüzde":
        return None
    for s in sorted(SAYI_SOZ, key=len, reverse=True):
        if w.startswith(s) and w[len(s):] in EKLER:
            return s
    return None


def sayi_oku(metin: str):
    """metindeki ilk sayı (rakam ya da Türkçe söz) ve bitiş konumu; bulunamazsa (None, -1)."""
    m = re.search(r"(\d+(?:[.,]\d+)*)", metin)
    rakam = None
    if m:
        t = m.group(1)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", t):
            rakam = (float(t.replace(".", "")), m.start(), m.end())
        else:
            rakam = (float(t.replace(",", ".")), m.start(), m.end())
        # "20 bin", "1,5 milyon": rakamdan sonra çarpan sözcüğü
        arka = metin[rakam[2]:].split()
        if arka and sayi_sozu(arka[0]) in ("bin", "milyon"):
            k = 1000 if sayi_sozu(arka[0]) == "bin" else 1_000_000
            rakam = (rakam[0] * k, rakam[1], metin.index(arka[0], rakam[2]) + len(arka[0]))
    kel = metin.split()
    en_iyi = None
    i = 0
    while i < len(kel):
        top, cur, j, bulundu = 0, 0, i, False
        while j < len(kel):
            w = sayi_sozu(kel[j]) or kel[j]
            if w in BIRLER:
                cur += BIRLER[w]
            elif w in ONLAR:
                cur += ONLAR[w]
            elif w == "yüz":
                cur = (cur or 1) * 100
            elif w == "bin":
                top += (cur or 1) * 1000; cur = 0
            elif w == "milyon":
                top += (cur or 1) * 1_000_000; cur = 0
            elif w == "buçuk" and (top or cur):
                cur += 0.5
            else:
                break
            bulundu = True; j += 1
        if bulundu:
            bas = len(" ".join(kel[:i])) + (1 if i else 0)
            son = len(" ".join(kel[:j]))
            en_iyi = (float(top + cur), bas, son)
            break
        i += 1
    adaylar = [x for x in (rakam, en_iyi) if x]
    if not adaylar:
        return None, -1
    x = min(adaylar, key=lambda t: t[1])
    return x[0], x[2]


def _eslesir(parca, hedef):
    """sözcük dizisi hedef sözcüklerle eşleşiyor mu (son sözcük ek alabilir, ötekiler de); puan döner"""
    if len(parca) != len(hedef):
        return 0.0
    for p, x in zip(parca[:-1], hedef[:-1]):
        if not (p.startswith(x) or (len(x) >= 5 and p.startswith(x[:-1]))):
            return 0.0
    son, h = parca[-1], hedef[-1]
    if son.startswith(h) or (len(h) >= 5 and son.startswith(h[:-1])):
        return 1.0 + 0.01 * sum(map(len, hedef))
    return difflib.SequenceMatcher(None, son[:len(h) + 1], h).ratio()


def _bul(metin: str, adlar: list[str], esik=0.8):
    kel = katla(metin).split()
    en, puan = None, 0.0
    for ad in adlar:
        a = katla(ad).split()
        if not a:
            continue
        for i in range(len(kel) - len(a) + 1):
            p = _eslesir(kel[i:i + len(a)], a)
            if p > puan:
                en, puan = ad, p
    return en if puan >= esik else None


def _katman_bul(metin: str, katmanlar: list[str]):
    """metinde geçen katman adı; Türkçe ek (binaları, yolların) ve küçük tanıma hatalarına dayanıklı.
    Tam ad geçmiyorsa çok sözcüklü adın ilk sözcüğü ('mahalleleri' -> 'mahalle sınırları'), yalnız tek adaysa."""
    k = _bul(metin, katmanlar)
    if k:
        return k
    bas = {}
    for ad in katmanlar:
        s = katla(ad).split()
        if len(s) > 1 and len(s[0]) >= 4:
            bas.setdefault(s[0], []).append(ad)
    aday = [v[0] for b_, v in bas.items() if len(v) == 1 and _bul(metin, [b_], esik=0.99)]
    return aday[0] if len(aday) == 1 else None


def _alan_bul(metin: str, alanlar: list[str]):
    return _bul(metin, alanlar or [], esik=0.9)


def cozumle(metin: str, katmanlar: list[str] | None = None, alanlar: dict[str, list[str]] | None = None) -> dict:
    katmanlar = katmanlar or []
    t = norm(metin)
    k = _katman_bul(t, katmanlar)
    var = lambda *ws: any(re.search(r"\b" + w, t) for w in ws)  # noqa: E731
    sonuc = {"metin": metin}

    if var("geri al"):
        return {**sonuc, "eylem": "bilinmiyor", "neden": "geri alma desteklenmiyor"}
    if re.search(r"seçi\w*(?:\s+\S+){0,3}?\s+(kaldır|temizle|iptal|sıfırla|bırak|boşalt)", t) or var("seçimsiz"):
        return {**sonuc, "eylem": "secimi_kaldir", **({"katman": k} if k else {})}
    if var("kaydet", "dışa aktar", "dışarı aktar", "çıktı al", "png", "pdf"):
        bicim = "pdf" if var("pdf") else "png"
        return {**sonuc, "eylem": "kaydet", "bicim": bicim}
    if var("ölçe"):
        m = re.search(r"1\s*[/:]\s*(\d[\d.]*)", t)
        if not m and "bölü" in t:
            n, _ = sayi_oku(t.split("bölü", 1)[1])
            if n:
                return {**sonuc, "eylem": "olcek", "olcek": int(n)}
        if m:
            return {**sonuc, "eylem": "olcek", "olcek": int(m.group(1).replace(".", ""))}
        t2 = re.sub(r"\bbire\b", " ", t)
        n, _ = sayi_oku(t2)
        if n:
            return {**sonuc, "eylem": "olcek", "olcek": int(n)}
    if var("tampon", "buffer", "çevresine", "etrafına", "etrafında"):
        n, son = sayi_oku(t)
        if n is None or not k:
            return {**sonuc, "eylem": "bilinmiyor", "neden": "tampon için katman ve mesafe gerekli"}
        birim = t[son:son + 12]
        if re.match(r"\s*(km|kilometre)", birim):
            n *= 1000
        return {**sonuc, "eylem": "tampon", "katman": k, "mesafe_m": float(n)}
    if var("etiket"):
        al = _alan_bul(t, (alanlar or {}).get(k, [])) if k else None
        kapat = var("kapat", "gizle", "kaldır", "sil", "istemiyorum")
        if not k:
            return {**sonuc, "eylem": "bilinmiyor", "neden": "hangi katmanın etiketi?"}
        r = {**sonuc, "eylem": "etiket_kapat" if kapat else "etiket_ac", "katman": k}
        if al and not kapat:
            r["alan"] = al
        return r
    if var("saydam", "şeffaf", "opaklı", "matlı"):
        if not k:
            return {**sonuc, "eylem": "bilinmiyor", "neden": "hangi katman?"}
        n, _ = sayi_oku(t)
        if var("yarı"):
            n = 50
        if n is None:
            n = 0 if var("kaldır", "opak yap", "saydamlığı kapat") else 50
        return {**sonuc, "eylem": "saydamlik", "katman": k, "saydamlik": max(0, min(100, int(n)))}
    renk = next((r for r in sorted(RENK, key=len, reverse=True) if re.search(r"\b" + r, t)), None)
    if renk and var("yap", "boya", "renk", "olsun", "çevir", "değiştir", "göster"):
        if not k:
            return {**sonuc, "eylem": "bilinmiyor", "neden": "hangi katmanın rengi?"}
        return {**sonuc, "eylem": "renk", "katman": k, "renk": RENK[renk], "renk_adi": renk}
    if var("seç", "bul", "filtrele", "işaretle"):
        if not k:
            return {**sonuc, "eylem": "bilinmiyor", "neden": "hangi katmanda seçim?"}
        al = _alan_bul(t, (alanlar or {}).get(k, []))
        n, son = sayi_oku(t)
        islec = None
        for w, o in ISLEC:
            if re.search(r"\b" + w, t):
                islec = o
                break
        if al and n is not None:
            return {**sonuc, "eylem": "sec", "katman": k, "alan": al, "islec": islec or "=", "deger": n}
        if al:
            # metin değer: alan adından sonra gelen sözcük ("türü okul olanları seç")
            ka = katla(al).split()
            kel = katla(t).split(); kel_o = t.split()
            m = None
            for i in range(len(kel) - len(ka) + 1):
                if _eslesir(kel[i:i + len(ka)], ka) >= 0.9 and i + len(ka) < len(kel_o):
                    m = kel_o[i + len(ka)]
                    break
            if m and m not in ("olan", "olanları", "olanlar"):
                return {**sonuc, "eylem": "sec", "katman": k, "alan": al, "islec": "=", "deger": m}
        if var("hepsini", "tümünü", "tamamını", "bütün"):
            return {**sonuc, "eylem": "sec", "katman": k, "hepsi": True}
        return {**sonuc, "eylem": "bilinmiyor", "neden": "seçim ölçütü anlaşılamadı"}
    if var("uzaklaş", "küçült", "geri çek", "uzaklaştır"):
        return {**sonuc, "eylem": "uzaklastir"}
    if var("tüm", "bütün", "hepsini", "tamamını", "her şey") and var("göster", "yakınlaş", "yaklaş", "sığdır", "gör", "kapsam", "odakla"):
        if not k:
            return {**sonuc, "eylem": "tum_kapsam"}
    if var("yakınlaş", "yaklaş", "zum", "zoom", "odakla", "odaklan", "git", "götür", "ortala", "sığdır", "büyüt"):
        if k:
            return {**sonuc, "eylem": "yaklas", "katman": k}
        if var("yakınlaştır", "büyüt", "zum yap", "yakınlaş", "yaklaş"):
            return {**sonuc, "eylem": "yakinlastir"}
    if var("kapat", "gizle", "görünmez", "kaldır", "sakla", "söndür", "devre dışı", "pasifleştir"):
        if k:
            return {**sonuc, "eylem": "gizle", "katman": k}
    if var("aç", "göster", "görünür", "getir", "ekranda", "aktifleştir", "etkinleştir", "devreye al"):
        if k:
            return {**sonuc, "eylem": "goster", "katman": k}
    return {**sonuc, "eylem": "bilinmiyor", "neden": "komut anlaşılamadı"}
