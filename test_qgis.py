"""Başsız QGIS sınaması: bellek katmanları kurar, Türkçe komutları çözümler ve QGIS'te uygular, etkisini denetler.
Çalıştır: "C:\\Program Files\\QGIS 4.2.3\\bin\\python-qgis.bat" test_qgis.py
"""
import os, sys, tempfile
from pathlib import Path
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from qgis.core import QgsApplication, QgsFeature, QgsGeometry, QgsPointXY, QgsProject, QgsVectorLayer  # noqa: E402

app = QgsApplication([], True); app.initQgis()
sys.path.append(str(Path(QgsApplication.prefixPath()) / "python" / "plugins"))
import processing  # noqa: E402
from processing.core.Processing import Processing  # noqa: E402
Processing.initialize()
from qgis.gui import QgsMapCanvas  # noqa: E402
from sesli_komut import komut, yurut  # noqa: E402

P = QgsProject.instance()


def katman(ad, tur, alanlar, nesneler):
    l = QgsVectorLayer(f"{tur}?crs=EPSG:4326&" + "&".join(f"field={a}:{t}" for a, t in alanlar), ad, "memory")
    pr = l.dataProvider(); fs = []
    for g, v in nesneler:
        f = QgsFeature(l.fields()); f.setGeometry(g); f.setAttributes(v); fs.append(f)
    pr.addFeatures(fs); l.updateExtents(); P.addMapLayer(l); return l


def kare(x, y, d=0.0005):
    return QgsGeometry.fromPolygonXY([[QgsPointXY(x, y), QgsPointXY(x + d, y), QgsPointXY(x + d, y + d), QgsPointXY(x, y + d)]])


bin_ = katman("binalar", "Polygon", [("kat_sayisi", "integer"), ("yapim_yili", "integer"), ("tur", "string")],
              [(kare(30.40 + i * 0.001, 40.77), [i + 1, 1990 + i, "konut" if i % 2 else "işyeri"]) for i in range(10)])
okul = katman("okullar", "Point", [("ogrenci_sayisi", "integer"), ("tur", "string"), ("ad", "string")],
              [(QgsGeometry.fromPointXY(QgsPointXY(30.40 + i * 0.002, 40.775)), [300 + 50 * i, ["lise", "ortaokul", "ilkokul"][i % 3], f"Okul {i}"]) for i in range(6)])
mah = katman("mahalle sınırları", "Polygon", [("nufus", "integer"), ("ad", "string")],
             [(kare(30.39 + i * 0.01, 40.76, 0.01), [5000 * (i + 1), f"Mahalle {i}"]) for i in range(5)])
yol = katman("yollar", "LineString", [("ad", "string")], [(QgsGeometry.fromPolylineXY([QgsPointXY(30.39, 40.77), QgsPointXY(30.45, 40.77)]), ["Cadde"])])

canvas = QgsMapCanvas(); canvas.resize(800, 600)
canvas.setLayers(list(P.mapLayers().values())); canvas.setDestinationCrs(bin_.crs()); canvas.zoomToFullExtent()
cikti = Path(tempfile.mkdtemp())
L, A = yurut.katman_adlari(), yurut.alan_adlari()

DENEY = [
    ("yolları gizle", lambda: not P.layerTreeRoot().findLayer(yol.id()).isVisible()),
    ("yolları göster", lambda: P.layerTreeRoot().findLayer(yol.id()).isVisible()),
    ("binaları kırmızı yap", lambda: bin_.renderer().symbol().color().name() == "#e31a1c"),
    ("mahalle sınırlarını yüzde yetmiş saydam yap", lambda: abs(mah.opacity() - 0.3) < 1e-6),
    ("okulları ad alanıyla etiketle", lambda: okul.labelsEnabled() and okul.labeling().settings().fieldName == "ad"),
    ("okulların etiketlerini kapat", lambda: not okul.labelsEnabled()),
    ("kat sayısı beşten büyük olan binaları seç", lambda: bin_.selectedFeatureCount() == 5),
    ("nüfusu 20 binden az olan mahalleleri seç", lambda: mah.selectedFeatureCount() == 3),
    ("türü lise olan okulları seç", lambda: okul.selectedFeatureCount() == 2),
    ("seçimi temizle", lambda: bin_.selectedFeatureCount() == 0 and okul.selectedFeatureCount() == 0),
    ("okulların çevresine 500 metre tampon oluştur", lambda: len(P.mapLayersByName("okullar tampon 500 m")) == 1
     and abs(next(P.mapLayersByName("okullar tampon 500 m")[0].getFeatures()).geometry().area() - 3.1214 * 500 ** 2) / (3.14 * 500 ** 2) < 0.02),
    ("binalar katmanına yakınlaş", lambda: canvas.extent().width() < 0.02),
    ("ölçeği bire beş bin yap", lambda: abs(canvas.scale() - 5000) / 5000 < 0.02),
    ("tüm katmanları göster", lambda: canvas.extent().width() > 0.05),
    ("haritayı png olarak kaydet", lambda: any(cikti.glob("*.png"))),
    ("haritayı pdf olarak kaydet", lambda: any(cikti.glob("*.pdf"))),
    ("bana bir kahve yap", None),
]
basari = 0
for metin, kontrol in DENEY:
    e = komut.cozumle(metin, L, A)
    try:
        ok, ileti = yurut.uygula(e, canvas, kayit_klasoru=str(cikti))
    except Exception as ex:
        ok, ileti = False, f"HATA {type(ex).__name__}: {ex}"
    canvas.refresh()
    if kontrol is None:
        iyi = not ok and e["eylem"] == "bilinmiyor"
    else:
        try:
            iyi = ok and bool(kontrol())
        except Exception as ex:
            iyi = False; ileti += f" | denetim hatası {ex}"
    basari += iyi
    print(("OK  " if iyi else "FAIL"), metin, "->", e["eylem"], "|", ileti, flush=True)
print(f"{basari}/{len(DENEY)} komut QGIS'te doğru etkiyi verdi")
app.exitQgis()
