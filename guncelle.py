"""Kaynakları okur, data/maclar.json'u günceller, site/ klasörünü üretir.

Çıkış kodu 1: en az bir kaynakta sorun var (eldeki maçlar korunur, site yine üretilir).
"""
from __future__ import annotations

import argparse
import html
import json
import sys
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import kaynaklar
from takvim import HAK_SAHIBI, ISTANBUL, KANAL_YOK, birlestir, ics

KOK = Path(__file__).parent
DURUM = KOK / "data" / "maclar.json"
ELLE = KOK / "data" / "elle_kanal.json"
NABIZ = KOK / "data" / "son_kontrol.txt"
GUNLER = ["Pzt", "Sal", "Çar", "Per", "Cum", "Cmt", "Paz"]


def sayfa(durum: dict[str, dict], simdi: datetime) -> str:
    satirlar = []
    for k in durum.values():
        t = datetime.fromisoformat(k["baslangic"]).replace(tzinfo=ISTANBUL)
        if t > simdi:
            kanal = k["kanal"] or HAK_SAHIBI.get(k["organizasyon"], KANAL_YOK)
            tarih = f"{t:%d.%m.%Y} {GUNLER[t.weekday()]} {t:%H:%M}"
            mac, kanal, tur = map(html.escape, (f"{k['ev']} - {k['deplasman']}", kanal,
                                                f"{k['organizasyon']}, {k['hafta']}"))
            satirlar.append(f"<li><b>{mac}</b>{tarih} | {kanal}<br>{tur}</li>")
    return (KOK / "sayfa.html").read_text("utf-8").replace("{{SATIRLAR}}", "\n".join(satirlar)).replace(
        "{{ZAMAN}}", f"{simdi:%d.%m.%Y %H:%M}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--zorla", action="store_true", help="toplu kayıp korumasını bir kez atla")
    zorla = ap.parse_args().zorla
    simdi = datetime.now(ISTANBUL)
    eski = json.loads(DURUM.read_text("utf-8")) if DURUM.exists() else {}

    sorunlar, yeni = [], {}
    for ad, oku in (("lig", kaynaklar.lig), ("kupa", kaynaklar.kupa), ("fotmob", kaynaklar.fotmob)):
        try:
            yeni[ad] = [m for m in oku() if m.zaman > simdi]
        except Exception as e:  # tek kaynağın bozulması ötekileri durdurmasın
            sorunlar.append(f"{ad}: {type(e).__name__}: {e}")
    elle = json.loads(ELLE.read_text("utf-8")) if ELLE.exists() else {}
    yeni = {ad: [replace(m, kanal=elle.get(m.baslangic[:10], "")) for m in ms] for ad, ms in yeni.items()}
    try:
        liste = kaynaklar.kanallar()
        yeni = {ad: kaynaklar.kanal_ekle(ms, liste) for ad, ms in yeni.items()}
    except Exception as e:
        sorunlar.append(f"kanal: {type(e).__name__}: {e}")

    durum, kayip = birlestir(eski, yeni, simdi, zorla)
    sorunlar += kayip
    for uid in durum.keys() | eski.keys():
        once, sonra = eski.get(uid), durum.get(uid)
        if once != sonra:
            k = sonra or once
            print("EKLENDİ  " if not once else "SİLİNDİ  " if not sonra else "DEĞİŞTİ  ",
                  k["baslangic"], k["ev"], "-", k["deplasman"], "|", k["kanal"])

    DURUM.write_text(json.dumps(durum, ensure_ascii=False, indent=1) + "\n", "utf-8")
    NABIZ.write_text(f"{simdi:%Y-%m}\n", "utf-8")  # ayda bir commit: GitHub 60 gün hareketsiz depoda cron'u kapatır
    site = KOK / "site"
    site.mkdir(exist_ok=True)
    (site / "fenerbahce.ics").write_text(ics(durum), "utf-8", newline="")
    (site / "index.html").write_text(sayfa(durum, simdi), "utf-8")
    for s in sorunlar:
        print(f"::error::{s}")
    return 1 if sorunlar else 0


if __name__ == "__main__":
    sys.exit(main())
