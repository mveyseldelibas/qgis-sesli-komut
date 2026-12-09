"""Konuşmalı ölçüm: test cümleleri seslen-tts ile 6 yetişkin/yaşlı sesle seslendirilir, faster-whisper (yerel, CPU) ile
yazıya çevrilir; yazı çözümleyiciye verilir. Tanıyıcıya katman adları ipucu (initial_prompt) olarak verilen ve verilmeyen
iki kip ölçülür. SINIR: sentetik ses temiz ve gürültüsüzdür; gerçek mikrofonda sonuç daha düşük olabilir.
Çalıştır (seslen-tts ve faster-whisper kurulu bir Python ile): python ses_olc.py [modeller=small,medium]
Çıktı: veri/ses/*.wav, veri/ses_sonuc.jsonl (cumle + asr_<model>[_ipucu] alanları)
"""
import json, sys, time
from pathlib import Path
import numpy as np
sys.stdout.reconfigure(encoding="utf-8")

KOK = Path(__file__).resolve().parent
SESLER = ["nehir", "ege", "ayse", "serdar", "hasan", "fatma"]
MODELLER = (sys.argv[1] if len(sys.argv) > 1 else "small,medium").split(",")


def main():
    from seslen_tts import Seslen, wav_yaz
    from faster_whisper import WhisperModel
    S = [json.loads(l) for l in (KOK / "veri" / "test_komutlar.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    bag = json.loads((KOK / "veri" / "test_baglam.json").read_text(encoding="utf-8"))
    ipucu = "Harita katmanları: " + ", ".join(bag["katmanlar"]) + ". Alanlar: kat sayısı, nüfus, tür, ad."
    sd = KOK / "veri" / "ses"; sd.mkdir(parents=True, exist_ok=True)
    try:
        t0 = time.time(); tts = Seslen()
        for i, s in enumerate(S):
            f = sd / f"{i:03d}.wav"; s["ses"] = SESLER[i % len(SESLER)]; s["wav"] = f.name
            if not f.exists():
                dalga = np.concatenate([np.asarray(p.dalga if hasattr(p, "dalga") else p.ses, np.float32)
                                        for p in tts.seslendir(s["cumle"], ses=s["ses"], ton="notr")])
                wav_yaz(str(f), dalga)
        print(f"seslendirme {len(S)} cümle {time.time() - t0:.0f} sn", flush=True)
        del tts
        for ad in MODELLER:
            m = WhisperModel(ad, device="cpu", compute_type="int8")
            for kip, ip in (("", None), ("_ipucu", ipucu)):
                t0 = time.time()
                for s in S:
                    seg, _ = m.transcribe(str(sd / s["wav"]), language="tr", beam_size=5, initial_prompt=ip, vad_filter=False)
                    s[f"asr_{ad}{kip}"] = " ".join(x.text.strip() for x in seg).strip()
                print(f"{ad}{kip}: {len(S)} cümle {time.time() - t0:.0f} sn ({(time.time() - t0) / len(S):.2f} sn/cümle)", flush=True)
            del m
    finally:
        pass
    (KOK / "veri" / "ses_sonuc.jsonl").write_text("\n".join(json.dumps(s, ensure_ascii=False) for s in S) + "\n", encoding="utf-8")
    print("BITTI", flush=True)


if __name__ == "__main__":
    main()
