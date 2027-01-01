"""Fikstür kaynakları. Her okuyucu yalnızca saati açıklanmış, oynanmamış maçları döndürür.

lig    TFF Süper Lig haftaları: programı açıklanmayan haftada saat alanı sayfada hiç yer almaz.
kupa   TFF Türkiye Kupası fikstürü.
fotmob FotMob'un herkese açık takvim akışı: UEFA kupaları ve Süper Kupa. 00:00 UTC = saat belli değil.
Kanal  sporekrani.com takım sayfasındaki schema.org verisi.
"""
from __future__ import annotations

import html
import json
import re
import time
import urllib.request
from dataclasses import replace
from datetime import datetime, timedelta, timezone

from takvim import ISTANBUL, Mac, slug

FB = "3592"  # TFF kulüp numarası
TFF_LIG = "https://www.tff.org/default.aspx?pageID=198"
TFF_KUPA = "https://www.tff.org/default.aspx?pageID=598"
FOTMOB = "https://pub.fotmob.com/prod/pub/api/v2/calendar/team/8695.ics"
SPOREKRANI = "https://www.sporekrani.com/home/team/fenerbahce"

KULUP = {
    "3592": "Fenerbahçe", "3604": "Galatasaray", "3596": "Trabzonspor", "3678": "Amed SF", "3606": "Gençlerbirliği",
    "3600": "Konyaspor", "3597": "Samsunspor", "3672": "Gaziantep FK", "3665": "Başakşehir", "3610": "Eyüpspor",
    "132": "Kocaelispor", "39": "Kasımpaşa", "51": "Alanyaspor", "3631": "Rizespor",
}
AYLAR = ["ocak", "subat", "mart", "nisan", "mayis", "haziran", "temmuz", "agustos", "eylul", "ekim", "kasim", "aralik"]


class KaynakHatasi(Exception):
    """Sayfa açılmadı ya da beklenen yapıda değil."""


def indir(url: str, kodlama: str = "utf-8") -> str:
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; calendar-sync/1.0)"})
    for deneme in range(4):
        try:
            with urllib.request.urlopen(istek, timeout=40) as y:
                return y.read().decode(kodlama, "replace")
        except OSError as e:
            hata = e
            time.sleep(5 * 2 ** deneme)
    raise KaynakHatasi(f"{url} açılmadı: {hata}")


def _kulup(no: str, ad: str) -> str:
    if no in KULUP:
        return KULUP[no]
    ad = re.sub(r"\s+A\.Ş\.?$", "", html.unescape(ad).strip())
    return " ".join(k if len(k) <= 2 else k[0] + k[1:].replace("I", "ı").replace("İ", "i").lower() for k in ad.split())


# --- TFF Süper Lig ---

def lig_haftalari(sayfa: str) -> list[int]:
    """Sezon listesinden Fenerbahçe'nin skoru girilmemiş haftaları."""
    haftalar, oynanmamis = 0, []
    parcalar = re.split(r">(\d+)\.Hafta</td>", sayfa)
    for no, blok in zip(parcalar[1::2], parcalar[2::2]):
        for ev, skor, dep in re.findall(r'kulupId=(\d+)">[^<]*</a></td>\s*<td[^>]*><a href="[^"]*macId=\d+">([^<]*)</a>'
                                        r'</td>\s*<td[^>]*><a href="[^"]*kulupId=(\d+)">', blok):
            if FB in (ev, dep):
                haftalar += 1
                if not re.search(r"\d", skor):
                    oynanmamis.append(int(no))
    if haftalar < 30:
        raise KaynakHatasi(f"TFF sezon listesinde {haftalar} Fenerbahçe maçı var, en az 30 bekleniyordu")
    return sorted(oynanmamis)


def lig_haftasi(sayfa: str, hafta: int) -> Mac | None:
    """Haftanın Fenerbahçe maçı; saati açıklanmadıysa None."""
    for satir in re.findall(r'(?s)<tr class="haftaninMaclariTr">(.*?)</tr>', sayfa):
        takimlar = re.findall(r'(?s)kulupID=(\d+)"[^>]*>\s*<span[^>]*>(.*?)</span>', satir)
        if len(takimlar) != 2 or FB not in (takimlar[0][0], takimlar[1][0]):
            continue
        tarih = re.search(r'lblTarih">\s*(\d\d)\.(\d\d)\.(\d{4})', satir)
        saat = re.search(r'lblSaat">\s*(\d\d:\d\d)', satir)
        if not tarih or not saat or saat[1] == "00:00":
            return None
        g, a, y = tarih.groups()
        return Mac(_kulup(*takimlar[0]), _kulup(*takimlar[1]), f"{y}-{a}-{g}T{saat[1]}", "Trendyol Süper Lig",
                   f"{hafta}. Hafta", "lig")
    raise KaynakHatasi(f"TFF {hafta}. hafta sayfasında Fenerbahçe maçı bulunamadı")


def lig() -> list[Mac]:
    maclar, bos = [], 0
    for hafta in lig_haftalari(indir(TFF_LIG, "windows-1254")):
        time.sleep(1)
        mac = lig_haftasi(indir(f"{TFF_LIG}&hafta={hafta}", "windows-1254"), hafta)
        if mac:
            maclar.append(mac)
        bos = 0 if mac else bos + 1
        if bos == 3:  # program birkaç hafta birden açıklanır; ötesine bakmaya gerek yok
            break
    return maclar


# --- TFF Türkiye Kupası ---

def kupa_coz(sayfa: str) -> list[Mac]:
    maclar, tur, goruldu = [], "", False
    for grup, tarih, no1, ad1, no2, ad2 in re.findall(
            r'(?s)lblGrup">([^<]*)</span>|lblTarih">([^<]*)</span>.*?lblTakim1"[^>]*kulupID=(\d+)">([^<]*)</a>'
            r'.*?lblTakim2"[^>]*kulupID=(\d+)">([^<]*)</a>', sayfa):
        if grup:
            tur = re.sub(r"\s*Maçları$", "", html.unescape(grup).strip())
            continue
        goruldu = True
        m = re.fullmatch(r"(\d{1,2}) (\S+) (\d{4}) (\d\d:\d\d)", html.unescape(tarih).strip())
        if FB in (no1, no2) and m and m[4] != "00:00":
            ay = AYLAR.index(slug(m[2])) + 1
            maclar.append(Mac(_kulup(no1, ad1), _kulup(no2, ad2), f"{m[3]}-{ay:02}-{int(m[1]):02}T{m[4]}",
                              "Ziraat Türkiye Kupası", tur, "kupa"))
    if not goruldu:
        raise KaynakHatasi("TFF kupa sayfasında hiç maç okunamadı")
    return maclar


def kupa() -> list[Mac]:
    return kupa_coz(indir(TFF_KUPA, "windows-1254"))


# --- FotMob: UEFA kupaları ve Süper Kupa ---

UEFA = {"Champions League": "UEFA Şampiyonlar Ligi", "Europa League": "UEFA Avrupa Ligi",
        "Conference League": "UEFA Konferans Ligi"}
TFF_YA_DA_ISTENMEYEN = re.compile(r"Süper Lig|Cup( Qualification)?|Club Friendlies")


def _uefa_turu(sira: int, organizasyon: str, t: datetime) -> str:
    lig_maci = 6 if organizasyon == "UEFA Konferans Ligi" else 8
    if sira <= lig_maci:
        return f"{sira}. Hafta"
    gun = (t.month, t.day)
    for son, ad in (((2, 29), "Play-off Turu"), ((3, 31), "Son 16 Turu"), ((4, 20), "Çeyrek Final"),
                    ((5, 15), "Yarı Final")):
        if gun <= son:
            return ad
    return "Final"


def fotmob_coz(metin: str) -> list[Mac]:
    metin = re.sub(r"\r?\n[ \t]", "", metin)
    etkinlikler = []
    for e in metin.split("BEGIN:VEVENT")[1:]:
        e = e.split("BEGIN:VALARM")[0]
        alan = {k: v.replace("\\,", ",").strip() for k, v in re.findall(r"(?m)^(DTSTART|SUMMARY|DESCRIPTION):(.*)$", e)}
        organizasyon = alan["DESCRIPTION"].split("\\n")[-1].strip()
        baslik = re.sub(r"^\W+|\s*\([^()]*\)$", "", alan["SUMMARY"])
        t = datetime.strptime(alan["DTSTART"], "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        etkinlikler.append((t, organizasyon, baslik))
    if not etkinlikler:
        raise KaynakHatasi("FotMob akışında hiç maç yok")
    maclar, sayac = [], {}
    for t, organizasyon, baslik in sorted(etkinlikler):
        if TFF_YA_DA_ISTENMEYEN.fullmatch(organizasyon):
            continue
        ana = organizasyon.removesuffix(" Qualification")
        yerel = t.astimezone(ISTANBUL)
        sira = sayac[organizasyon] = sayac.get(organizasyon, 0) + 1
        if organizasyon == "Super Cup":
            ad, tur = "Turkcell Süper Kupa", "Yarı Final" if sira == 1 else "Final"
        elif ana in UEFA:
            ad = UEFA[ana]
            tur = "Eleme Turu" if ana != organizasyon else _uefa_turu(sira, ad, yerel)
        else:
            print(f"::warning::FotMob'da tanınmayan organizasyon atlandı: {organizasyon} ({baslik})")
            continue
        if (t.hour, t.minute) != (0, 0):
            ev, dep = baslik.split(" - ", 1)
            maclar.append(Mac(ev.strip(), dep.strip(), f"{yerel:%Y-%m-%dT%H:%M}", ad, tur, "fotmob"))
    return maclar


def fotmob() -> list[Mac]:
    return fotmob_coz(indir(FOTMOB))


# --- Kanal ---

def kanallar_coz(sayfa: str) -> list[tuple[datetime, str, str]]:
    """(başlangıç, organizasyon, kanal) listesi; yalnızca futbol A takımı."""
    def gez(o):
        if isinstance(o, dict):
            yield o
        for v in o.values() if isinstance(o, dict) else o if isinstance(o, list) else ():
            yield from gez(v)

    dugumler = [d for b in re.findall(r'(?s)<script[^>]*application/ld\+json[^>]*>(.*?)</script>', sayfa)
                for d in gez(json.loads(b))]
    yayin: dict[str, list[str]] = {}
    for d in dugumler:
        if d.get("@type") == "BroadcastEvent" and "publishedOn" in d:
            liste = yayin.setdefault(d["broadcastOfEvent"]["@id"], [])
            servisler = d["publishedOn"] if isinstance(d["publishedOn"], list) else [d["publishedOn"]]
            for servis in servisler:
                ad = re.sub(r"(?i)^bein sports?", "beIN SPORTS", servis["name"].strip())
                if ad not in liste:
                    liste.append(ad)
    if not yayin:
        raise KaynakHatasi("sporekrani sayfasında yayın verisi bulunamadı")
    return [(datetime.fromisoformat(d["startDate"]), d.get("organizer", {}).get("name", ""), " / ".join(yayin[d["@id"]]))
            for d in dugumler
            if d.get("@type") == "SportsEvent" and d.get("sport") == "Futbol" and d.get("@id") in yayin
            and any(d.get(t, {}).get("@id", "").endswith("/team/fenerbahce#team") for t in ("homeTeam", "awayTeam"))]


def kanal_ekle(maclar: list[Mac], liste: list[tuple[datetime, str, str]]) -> list[Mac]:
    def bul(m: Mac) -> str:
        for t, organizasyon, kanal in liste:
            ortak = set(slug(organizasyon).split("-")) & set(slug(m.organizasyon).split("-")) - {"uefa", "super"}
            if ortak and abs(t - m.zaman) <= timedelta(hours=2):
                return kanal
        return m.kanal
    return [replace(m, kanal=bul(m)) for m in maclar]


def kanallar() -> list[tuple[datetime, str, str]]:
    return kanallar_coz(indir(SPOREKRANI))
