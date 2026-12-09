"""Yerel ses hizmeti: mikrofon -> faster-whisper (CPU, internetsiz) -> QGIS 'Sesli Komut' eklentisi (127.0.0.1:47613).

Küçük bir pencere açar. Tek tuşla kullanılır: Boşluk ya da büyük düğme kaydı başlatır, aynı tuş bitirir (en çok 10 sn).
Tanıyıcıya o anki projenin katman adları ipucu olarak verilir (ses_olc.py ölçümünde zararı da yararı da görülmedi;
alışılmadık katman adlarında yardımcı olması beklenir, ölçülmedi).
Sonuç pencerede büyük yazıyla gösterilir; isteğe bağlı olarak sesli okunur (--oku, seslen-tts kuruluysa).

    python ses_hizmeti.py [--model small|medium] [--oku] [--port 47613]
Gerekenler: pip install faster-whisper sounddevice numpy   (model ilk kullanımda bir kez iner: small ~460 MB)
"""
import argparse, json, queue, socket, threading, time
import tkinter as tk

import numpy as np

ORAN = 16000


class Hizmet:
    def __init__(self, a):
        self.a = a; self.kayit = False; self.parcalar = []; self.akis = None; self.q = queue.Queue()
        self.k = tk.Tk(); self.k.title("Sesli Komut"); self.k.geometry("520x260")
        self.dugme = tk.Button(self.k, text="Konuş  (Boşluk)", font=("Segoe UI", 20), command=self.degistir)
        self.dugme.pack(fill="x", padx=12, pady=12)
        self.yazi = tk.Label(self.k, text="model yükleniyor…", font=("Segoe UI", 14), wraplength=490, justify="left")
        self.yazi.pack(fill="both", expand=True, padx=12)
        self.k.bind("<space>", lambda e: self.degistir())
        threading.Thread(target=self._yukle, daemon=True).start()
        self.k.after(100, self._kuyruk)

    def _yukle(self):
        from faster_whisper import WhisperModel
        self.model = WhisperModel(self.a.model, device="cpu", compute_type="int8")
        self.tts = None
        if self.a.oku:
            try:
                from seslen_tts import Seslen
                self.tts = Seslen()
            except Exception:
                self.tts = None
        self.q.put(("yazi", "hazır. Boşluğa basıp komutu söyleyin."))

    def _kuyruk(self):
        while not self.q.empty():
            tur, v = self.q.get()
            if tur == "yazi":
                self.yazi.config(text=v)
        self.k.after(100, self._kuyruk)

    def _istek(self, j):
        with socket.create_connection(("127.0.0.1", self.a.port), timeout=30) as s:
            s.sendall((json.dumps(j, ensure_ascii=False) + "\n").encode("utf-8"))
            b = b""
            while not b.endswith(b"\n"):
                c = s.recv(65536)
                if not c:
                    break
                b += c
        return json.loads(b.decode("utf-8"))

    def degistir(self):
        import sounddevice as sd
        if not hasattr(self, "model"):
            return
        if not self.kayit:
            self.parcalar = []; self.kayit = True; self.bas = time.time()
            self.akis = sd.InputStream(samplerate=ORAN, channels=1, dtype="float32",
                                       callback=lambda d, *_: self.parcalar.append(d.copy()))
            self.akis.start(); self.dugme.config(text="Dinliyorum… bitirmek için Boşluk")
            self.k.after(10000, lambda: self.kayit and self.degistir())
        else:
            self.kayit = False; self.akis.stop(); self.akis.close(); self.dugme.config(text="Konuş  (Boşluk)")
            ses = np.concatenate(self.parcalar)[:, 0] if self.parcalar else np.zeros(1, np.float32)
            threading.Thread(target=self._isle, args=(ses,), daemon=True).start()

    def _isle(self, ses):
        try:
            try:
                b = self._istek({"sor": "katmanlar"})
                ipucu = "Harita katmanları: " + ", ".join(b.get("katmanlar", [])) + "."
            except OSError:
                self.q.put(("yazi", "QGIS'e bağlanılamadı: 'Sesli Komut' eklentisi açık mı?")); return
            seg, _ = self.model.transcribe(ses, language="tr", beam_size=5, initial_prompt=ipucu)
            metin = " ".join(s.text.strip() for s in seg).strip()
            if not metin:
                self.q.put(("yazi", "ses duyulmadı, yeniden deneyin")); return
            c = self._istek({"metin": metin})
            self.q.put(("yazi", f"“{metin}”\n→ {c.get('ileti')}"))
            if self.tts:
                import sounddevice as sd
                d = np.concatenate([p.ses for p in self.tts.seslendir(c.get("ileti", ""), ses="ayse", ton="notr")])
                sd.play(d, 24000)
        except Exception as ex:
            self.q.put(("yazi", f"hata: {ex}"))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--model", default="small"); ap.add_argument("--oku", action="store_true")
    ap.add_argument("--port", type=int, default=47613)
    Hizmet(ap.parse_args()).k.mainloop()
