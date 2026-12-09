"""QGIS eklentisi: Türkçe komut paneli + yerel ses hizmeti için 127.0.0.1 TCP dinleyici.

Panel: komutu yazıp Enter (klavye ile de tam kullanılabilir). Ses hizmeti (ses_hizmeti.py, ayrı süreç) konuşmayı
yazıya çevirip buraya gönderir; çözümleme ve uygulama QGIS içinde yapılır, katman ve alan adları canlı projeden gelir.
Protokol: satır başına JSON. {"metin": "..."} -> {"tamam": bool, "ileti": "...", "eylem": {...}}
                             {"sor": "katmanlar"} -> {"katmanlar": [...], "alanlar": {...}}
"""
import json

from qgis.core import Qgis, QgsMessageLog
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtNetwork import QHostAddress, QTcpServer
from qgis.PyQt.QtWidgets import QDockWidget, QLabel, QLineEdit, QListWidget, QVBoxLayout, QWidget

from . import komut, yurut

PORT = 47613


class SesliKomut:
    def __init__(self, iface):
        self.iface = iface; self.dock = None; self.sunucu = None

    # ---------------------------------------------------------------- QGIS eklenti arayüzü
    def initGui(self):
        w = QWidget(); lay = QVBoxLayout(w)
        bilgi = QLabel("Komut yazın ya da ses hizmetiyle söyleyin. Örnek: \"binaları kırmızı yap\", "
                       "\"okulların çevresine 500 metre tampon\", \"ölçeği bire beş bin yap\".")
        bilgi.setWordWrap(True)
        self.giris = QLineEdit(); self.giris.setPlaceholderText("komut…"); self.giris.returnPressed.connect(self._yazili)
        self.giris.setAccessibleName("Harita komutu")
        self.gecmis = QListWidget(); self.gecmis.setAccessibleName("Komut geçmişi")
        for x in (bilgi, self.giris, self.gecmis):
            lay.addWidget(x)
        self.dock = QDockWidget("Sesli Komut"); self.dock.setObjectName("SesliKomutPaneli"); self.dock.setWidget(w)
        self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.dock)
        self.sunucu = QTcpServer()
        if self.sunucu.listen(QHostAddress(QHostAddress.SpecialAddress.LocalHost), PORT):
            self.sunucu.newConnection.connect(self._baglanti)
            self._yaz(f"ses hizmeti için dinleniyor: 127.0.0.1:{PORT}")
        else:
            self._yaz(f"port {PORT} açılamadı; yalnız yazılı komut")

    def unload(self):
        if self.sunucu:
            self.sunucu.close()
        if self.dock:
            self.iface.removeDockWidget(self.dock); self.dock.deleteLater()

    # ---------------------------------------------------------------- işleme
    def isle(self, metin: str) -> dict:
        e = komut.cozumle(metin, yurut.katman_adlari(), yurut.alan_adlari())
        try:
            tamam, ileti = yurut.uygula(e, self.iface.mapCanvas())
        except Exception as ex:  # QGIS'i düşürme; kullanıcıya söyle
            tamam, ileti = False, f"hata: {ex}"
            QgsMessageLog.logMessage(repr(ex), "Sesli Komut", Qgis.MessageLevel.Warning)
        self._yaz(f"{'✓' if tamam else '?'} {metin}  →  {ileti}")
        return {"tamam": tamam, "ileti": ileti, "eylem": {k: v for k, v in e.items() if k != "metin"}}

    def _yazili(self):
        t = self.giris.text().strip()
        if t:
            self.isle(t); self.giris.clear()

    def _yaz(self, s):
        self.gecmis.insertItem(0, s)
        self.iface.statusBarIface().showMessage(s, 6000)

    def _baglanti(self):
        sok = self.sunucu.nextPendingConnection()
        if sok.peerAddress().toString() not in ("127.0.0.1", "::1", "::ffff:127.0.0.1"):
            sok.close(); return

        def oku():
            while sok.canReadLine():
                try:
                    j = json.loads(bytes(sok.readLine()).decode("utf-8"))
                    if j.get("sor") == "katmanlar":
                        cevap = {"katmanlar": yurut.katman_adlari(), "alanlar": yurut.alan_adlari()}
                    else:
                        cevap = self.isle(str(j.get("metin", ""))[:300])
                except Exception as ex:
                    cevap = {"tamam": False, "ileti": f"geçersiz istek: {ex}"}
                sok.write((json.dumps(cevap, ensure_ascii=False) + "\n").encode("utf-8"))
        sok.readyRead.connect(oku)
