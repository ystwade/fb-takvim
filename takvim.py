"""Maç modeli, durum birleştirme ve .ics üretimi. Ağ erişimi yok; yalnızca standart kütüphane."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

ISTANBUL = ZoneInfo("Europe/Istanbul")
SURE = timedelta(hours=2)
UYARI_DAKIKA = 10
GECMIS_GUN = 365  # bundan eski maçlar akıştan düşer
KANAL_YOK = "Kanal açıklanmadı"
# Maça özel kanal henüz listelenmediyse yayın hakkı sahibinin adı yazılır. Türkiye Kupası ve
# Süper Kupa'da maç ATV, A Spor ve A2 arasında değiştiği için tahmin yürütülmez.
HAK_SAHIBI = {"Trendyol Süper Lig": "beIN SPORTS", "UEFA Şampiyonlar Ligi": "TRT"}


@dataclass(frozen=True)
class Mac:
    ev: str
    deplasman: str
    baslangic: str  # İstanbul saatiyle ISO, ör. 2027-01-16T19:00
    organizasyon: str
    hafta: str
    kaynak: str  # lig | kupa | fotmob
    kanal: str = ""

    @property
    def zaman(self) -> datetime:
        return datetime.fromisoformat(self.baslangic).replace(tzinfo=ISTANBUL)

    @property
    def uid(self) -> str:
        # Tarih/saat/kanal UID'ye girmez: değişince aynı etkinlik güncellenir.
        # Ligde eşleşme sezonda tektir; kupalarda aynı rakip başka turda yine gelebilir.
        z = self.zaman
        sezon = z.year if z.month >= 7 else z.year - 1
        tur = "" if self.kaynak == "lig" else self.hafta
        return slug(f"{sezon} {self.organizasyon} {tur} {self.ev} {self.deplasman}") + "@fb-takvim"


def slug(s: str) -> str:
    s = s.replace("ı", "i").replace("İ", "I")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def birlestir(eski: dict[str, dict], yeni: dict[str, list[Mac]], simdi: datetime,
              zorla: bool = False) -> tuple[dict[str, dict], list[str]]:
    """Önceki durumla kaynaklardan gelen maçları birleştirir; (yeni durum, sorunlar) döndürür.

    yeni: kaynak adı -> maçlar. Okunamayan kaynak sözlükte hiç yer almaz, onun maçları aynen korunur
    (ICSx5 akışta göremediği etkinliği telefondan siler, o yüzden eksik akış yayınlanmamalı).
    degisti yalnızca içerik değişince artar: ICSx5 güncellemeyi LAST-MODIFIED'a göre uygular.
    """
    sorunlar, silinecek = [], set()
    gelen = {m.uid: m for maclar in yeni.values() for m in maclar}
    for kaynak in yeni:
        gelecek = {u for u, k in eski.items() if k["kaynak"] == kaynak and _zaman(k) > simdi}
        kayip = gelecek - gelen.keys()
        if len(kayip) >= 2 and kayip == gelecek and not zorla:
            sorunlar.append(f"{kaynak}: bilinen {len(kayip)} gelecek maçın hepsi kayboldu, silinmedi")
        else:
            silinecek |= kayip

    damga = simdi.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    sinir = simdi - timedelta(days=GECMIS_GUN)
    sonuc = {u: k for u, k in eski.items() if u not in silinecek and _zaman(k) > sinir}
    for uid, mac in gelen.items():
        onceki, alanlar = eski.get(uid), asdict(mac)
        if onceki and not alanlar["kanal"] and onceki["baslangic"] == alanlar["baslangic"]:
            alanlar["kanal"] = onceki["kanal"]  # bilinen kanalı geçici boşlukla silme
        if not onceki or any(onceki.get(a) != d for a, d in alanlar.items()):
            sonuc[uid] = alanlar | {"seq": onceki["seq"] + 1 if onceki else 0, "degisti": damga}
    return dict(sorted(sonuc.items(), key=lambda kv: (kv[1]["baslangic"], kv[0]))), sorunlar


def _zaman(kayit: dict) -> datetime:
    return datetime.fromisoformat(kayit["baslangic"]).replace(tzinfo=ISTANBUL)


def _kacis(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _katla(satir: str) -> str:
    """RFC 5545: satır en çok 75 bayt; çok baytlı karakterler bölünmez."""
    parcalar, parca, boy = [], "", 0
    for ch in satir:
        b = len(ch.encode())
        if boy + b > 75:
            parcalar.append(parca)
            parca, boy = " ", 1
        parca += ch
        boy += b
    return "\r\n".join(parcalar + [parca])


def ics(durum: dict[str, dict]) -> str:
    s = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//fb-takvim//TR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Fenerbahçe Maçları", "NAME:Fenerbahçe Maçları", "X-WR-TIMEZONE:Europe/Istanbul",
         "REFRESH-INTERVAL;VALUE=DURATION:PT4H", "X-PUBLISHED-TTL:PT4H"]
    for uid, k in durum.items():
        bas = _zaman(k).astimezone(timezone.utc)
        kanal = k["kanal"] or HAK_SAHIBI.get(k["organizasyon"], KANAL_YOK)
        baslik = f"⚽ {k['ev']} - {k['deplasman']} | {kanal}"
        aciklama = "\n".join(filter(None, [
            f"Organizasyon: {k['organizasyon']}",
            f"Hafta/Tur: {k['hafta']}" if k["hafta"] else "",
            f"Yayın: {kanal}"]))
        s += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{k['degisti']}", f"LAST-MODIFIED:{k['degisti']}",
              f"SEQUENCE:{k['seq']}", f"DTSTART:{bas:%Y%m%dT%H%M%SZ}", f"DTEND:{bas + SURE:%Y%m%dT%H%M%SZ}",
              f"SUMMARY:{_kacis(baslik)}", f"DESCRIPTION:{_kacis(aciklama)}"]
        s += ["BEGIN:VALARM", "ACTION:DISPLAY", f"TRIGGER:-PT{UYARI_DAKIKA}M", f"DESCRIPTION:{_kacis(baslik)}",
              "END:VALARM", "END:VEVENT"]
    s.append("END:VCALENDAR")
    return "\r\n".join(map(_katla, s)) + "\r\n"
