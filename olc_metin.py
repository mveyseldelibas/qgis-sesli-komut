"""Çözümleyici ölçümü (yazılı metin). Set her tohumda çift sıra = gelistirme, tek sıra = test olarak bölünür;
kurallar yalnız geliştirme yarısına bakılarak düzeltilir, test yarısı yalnız puanlanır.
Doğru: beklenen bütün yuvalar eşleşir. Tehlikeli hata: 'bilinmiyor' yerine YANLIŞ bir eylem (kullanıcıya sormadan yanlış iş).
Güvenli hata: anlaşılır komutta 'bilinmiyor' (sorar, iş yapmaz).
Kullanım: python olc_metin.py [gelistirme|test|hepsi] [--ayrinti] [--metin-alani asr_alanı] [--dosya veri/test_komutlar.jsonl]
"""
import argparse, json, sys
from collections import Counter, defaultdict
from pathlib import Path
sys.stdout.reconfigure(encoding="utf-8")
KOK = Path(__file__).resolve().parent
sys.path.insert(0, str(KOK))
from sesli_komut.komut import cozumle  # noqa: E402


def esit(b, c):
    for k, v in b.items():
        if k not in c:
            return False
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            try:
                if abs(float(c[k]) - float(v)) > 1e-6:
                    return False
            except (TypeError, ValueError):
                return False
        elif str(c[k]).casefold() != str(v).casefold():
            return False
    return True


def bol(satirlar):
    sira = defaultdict(int); out = []
    for s in satirlar:
        i = sira[s["tohum"]]; sira[s["tohum"]] += 1
        out.append({**s, "bolum": "gelistirme" if i % 2 == 0 else "test"})
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("bolum", nargs="?", default="test"); ap.add_argument("--ayrinti", action="store_true")
    ap.add_argument("--metin-alani", default="cumle"); ap.add_argument("--dosya", default=str(KOK / "veri" / "test_komutlar.jsonl"))
    ap.add_argument("--json")
    a = ap.parse_args()
    bag = json.loads((KOK / "veri" / "test_baglam.json").read_text(encoding="utf-8"))
    S = bol([json.loads(l) for l in Path(a.dosya).read_text(encoding="utf-8").splitlines() if l.strip()])
    if a.bolum != "hepsi":
        S = [s for s in S if s["bolum"] == a.bolum]
    say = Counter(); tur = defaultdict(Counter); hatalar = []
    for s in S:
        c = cozumle(s[a.metin_alani], bag["katmanlar"], bag["alanlar"])
        b = s["beklenen"]
        if esit(b, c):
            sonuc = "dogru"
        elif c["eylem"] == "bilinmiyor":
            sonuc = "guvenli_hata"
        else:
            sonuc = "tehlikeli_hata"
        say[sonuc] += 1; tur[b["eylem"]][sonuc] += 1
        if sonuc != "dogru":
            hatalar.append((sonuc, s[a.metin_alani], b, {k: v for k, v in c.items() if k != "metin"}))
    n = len(S)
    print(f"{a.bolum}: {n} cümle | doğru {say['dogru']} ({say['dogru'] / n:.1%}) | güvenli hata {say['guvenli_hata']} "
          f"({say['guvenli_hata'] / n:.1%}) | tehlikeli hata {say['tehlikeli_hata']} ({say['tehlikeli_hata'] / n:.1%})")
    for e, c in sorted(tur.items()):
        m = sum(c.values()); print(f"  {e:14s} {c['dogru']}/{m}" + (f"  tehlikeli {c['tehlikeli_hata']}" if c["tehlikeli_hata"] else ""))
    if a.ayrinti:
        for h in hatalar:
            print(" ", h[0], "|", h[1], "| beklenen", h[2], "| çıkan", h[3])
    if a.json:
        Path(a.json).write_text(json.dumps({"bolum": a.bolum, "n": n, **say, "tur": {k: dict(v) for k, v in tur.items()}},
                                           ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
