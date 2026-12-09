"""Eylem sözlüğünü (komut.cozumle çıktısı) QGIS'te uygular. Her eylem (basarili, ileti) döner; ileti Türkçe ve kısadır.
Arayüzden bağımsızdır: canvas verilirse harita işlemleri de yapılır (QGIS dışında, testte canvas=None olabilir)."""
from __future__ import annotations

import datetime
import math
from pathlib import Path

from qgis.core import (QgsCoordinateReferenceSystem, QgsLayoutExporter, QgsLayoutItemMap, QgsLayoutPoint, QgsLayoutSize,
                       QgsPalLayerSettings, QgsPrintLayout, QgsProject, QgsSingleSymbolRenderer, QgsSymbol, QgsUnitTypes,
                       QgsVectorLayer, QgsVectorLayerSimpleLabeling, QgsWkbTypes)
from qgis.PyQt.QtGui import QColor


def katman_adlari(proje=None):
    proje = proje or QgsProject.instance()
    return [l.name() for l in proje.mapLayers().values()]


def alan_adlari(proje=None):
    proje = proje or QgsProject.instance()
    return {l.name(): [f.name() for f in l.fields()] for l in proje.mapLayers().values() if isinstance(l, QgsVectorLayer)}


def _katman(ad, proje):
    k = proje.mapLayersByName(ad)
    return k[0] if k else None


def _utm(layer):
    e = layer.extent()
    src = layer.crs()
    if src.isGeographic():
        lon, lat = e.center().x(), e.center().y()
    else:
        from qgis.core import QgsCoordinateTransform
        tr = QgsCoordinateTransform(src, QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
        c = tr.transform(e.center()); lon, lat = c.x(), c.y()
    zon = int(math.floor((lon + 180) / 6) + 1)
    return QgsCoordinateReferenceSystem(f"EPSG:{(32600 if lat >= 0 else 32700) + zon}")


def uygula(e: dict, canvas=None, proje=None, kayit_klasoru: str | None = None):
    proje = proje or QgsProject.instance()
    ey = e.get("eylem")
    lyr = _katman(e["katman"], proje) if e.get("katman") else None
    if e.get("katman") and lyr is None:
        return False, f"'{e['katman']}' adlı katman yok"
    if ey == "bilinmiyor":
        return False, "Anlayamadım" + (f" ({e['neden']})" if e.get("neden") else "") + ". Komutu başka sözlerle söyler misiniz?"
    if ey in ("goster", "gizle"):
        dugum = proje.layerTreeRoot().findLayer(lyr.id())
        dugum.setItemVisibilityChecked(ey == "goster")
        return True, f"{lyr.name()} {'gösterildi' if ey == 'goster' else 'gizlendi'}"
    if ey == "yaklas":
        if canvas is None:
            return True, f"{lyr.name()} kapsamı (harita yok)"
        canvas.setExtent(canvas.mapSettings().layerExtentToOutputExtent(lyr, lyr.extent())); canvas.refresh()
        return True, f"{lyr.name()} katmanına yakınlaşıldı"
    if ey in ("yakinlastir", "uzaklastir", "tum_kapsam", "olcek"):
        if canvas is None:
            return True, "harita yok"
        if ey == "yakinlastir":
            canvas.zoomIn()
        elif ey == "uzaklastir":
            canvas.zoomOut()
        elif ey == "tum_kapsam":
            canvas.zoomToFullExtent()
        else:
            canvas.zoomScale(float(e["olcek"]))
        canvas.refresh()
        return True, {"yakinlastir": "yakınlaştırıldı", "uzaklastir": "uzaklaştırıldı", "tum_kapsam": "bütün katmanlar gösteriliyor",
                      "olcek": f"ölçek 1:{int(e.get('olcek', 0)):,}".replace(",", ".")}[ey]
    if ey == "renk":
        if not isinstance(lyr, QgsVectorLayer):
            return False, "renk yalnız vektör katmanda değişir"
        r = lyr.renderer()
        if not isinstance(r, QgsSingleSymbolRenderer):
            r = QgsSingleSymbolRenderer(QgsSymbol.defaultSymbol(lyr.geometryType())); lyr.setRenderer(r)
        r.symbol().setColor(QColor(e["renk"]))
        lyr.triggerRepaint(); lyr.emitStyleChanged()
        return True, f"{lyr.name()} {e.get('renk_adi', e['renk'])} yapıldı"
    if ey == "saydamlik":
        lyr.setOpacity(1 - float(e["saydamlik"]) / 100); lyr.triggerRepaint()
        return True, f"{lyr.name()} saydamlığı %{int(e['saydamlik'])}"
    if ey in ("etiket_ac", "etiket_kapat"):
        if not isinstance(lyr, QgsVectorLayer):
            return False, "etiket yalnız vektör katmanda"
        if ey == "etiket_kapat":
            lyr.setLabelsEnabled(False); lyr.triggerRepaint()
            return True, f"{lyr.name()} etiketleri kapatıldı"
        s = QgsPalLayerSettings(); s.fieldName = e.get("alan") or lyr.displayField() or lyr.fields()[0].name()
        lyr.setLabeling(QgsVectorLayerSimpleLabeling(s)); lyr.setLabelsEnabled(True); lyr.triggerRepaint()
        return True, f"{lyr.name()} '{s.fieldName}' alanıyla etiketlendi"
    if ey == "sec":
        if e.get("hepsi"):
            lyr.selectAll()
        else:
            d = e["deger"]
            if isinstance(d, (int, float)):
                deg = str(int(d)) if float(d).is_integer() else str(d)
                ifade = f"\"{e['alan']}\" {e['islec']} {deg}"
            else:
                ifade = f"lower(\"{e['alan']}\") = lower('{str(d).replace(chr(39), '')}')"
            lyr.selectByExpression(ifade)
        return True, f"{lyr.name()}: {lyr.selectedFeatureCount()} nesne seçildi"
    if ey == "secimi_kaldir":
        for l in proje.mapLayers().values():
            if isinstance(l, QgsVectorLayer):
                l.removeSelection()
        return True, "seçim temizlendi"
    if ey == "tampon":
        import processing
        hedef = _utm(lyr)
        ara = processing.run("native:reprojectlayer", {"INPUT": lyr, "TARGET_CRS": hedef, "OUTPUT": "memory:"})["OUTPUT"]
        t = processing.run("native:buffer", {"INPUT": ara, "DISTANCE": float(e["mesafe_m"]), "SEGMENTS": 8, "DISSOLVE": False,
                                             "END_CAP_STYLE": 0, "JOIN_STYLE": 0, "MITER_LIMIT": 2, "OUTPUT": "memory:"})["OUTPUT"]
        m = int(e["mesafe_m"])
        t.setName(f"{lyr.name()} tampon {m} m"); proje.addMapLayer(t)
        return True, f"{lyr.name()} için {m} m tampon eklendi ({t.featureCount()} nesne)"
    if ey == "kaydet":
        klasor = Path(kayit_klasoru or (Path.home() / "Documents"))
        klasor.mkdir(parents=True, exist_ok=True)
        ad = klasor / f"harita_{datetime.datetime.now():%Y%m%d_%H%M%S}.{e.get('bicim', 'png')}"
        if canvas is None:
            return False, "harita penceresi yok"
        if e.get("bicim") == "pdf":
            lay = QgsPrintLayout(proje); lay.initializeDefaults()
            harita = QgsLayoutItemMap(lay); harita.attemptMove(QgsLayoutPoint(10, 10, QgsUnitTypes.LayoutMillimeters))
            harita.attemptResize(QgsLayoutSize(277, 190, QgsUnitTypes.LayoutMillimeters))
            harita.setExtent(canvas.extent()); harita.setCrs(canvas.mapSettings().destinationCrs()); lay.addLayoutItem(harita)
            QgsLayoutExporter(lay).exportToPdf(str(ad), QgsLayoutExporter.PdfExportSettings())
        else:
            from qgis.core import QgsMapRendererParallelJob
            job = QgsMapRendererParallelJob(canvas.mapSettings()); job.start(); job.waitForFinished()
            job.renderedImage().save(str(ad), "PNG")
        return True, f"kaydedildi: {ad}"
    return False, f"bu eylem desteklenmiyor: {ey}"
