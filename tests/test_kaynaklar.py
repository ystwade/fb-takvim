import json
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
import kaynaklar as k  # noqa: E402
from takvim import Mac  # noqa: E402


def hafta_satiri(tarih, saat, ev=("3600", "TÜMOSAN KONYASPOR"), dep=("3592", "FENERBAHÇE A.Ş.")):
    s = f'<span id="x_lblSaat">{saat}</span>' if saat else ""
    return (f'<tr class="haftaninMaclariTr"><td><span id="x_lblTarih">{tarih}</span>{s}</td>'
            f'<td><a href="Default.aspx?pageId=28&kulupID={ev[0]}" id="a">\n <span id="b">{ev[1]}</span></a></td>'
            f'<td><a href="Default.aspx?pageId=28&kulupID={dep[0]}" id="c">\n <span id="d">{dep[1]}</span></a></td></tr>')


def sezon(skorlar):
    return "".join(
        f'<td class="x">{i}.Hafta</td><a href="/Default.aspx?pageID=28&kulupId=3592">FENERBAHÇE A.Ş.</a></td>\n'
        f'<td class="y"><a href="/Default.aspx?pageID=29&macId={i}">{s}</a></td>\n'
        f'<td class="z"><a href="/Default.aspx?pageID=28&kulupId=39">KASIMPAŞA A.Ş.</a></td>'
        for i, s in enumerate(skorlar, 1))


def kupa_satiri(grup, tarih, no1, ad1, no2, ad2):
    g = f'<span id="c_lblGrup">{grup}</span>' if grup else ""
    return (f'{g}<span id="c_lblTarih">{tarih}</span><a id="c_lblTakim1" href="D.aspx?pageID=28&amp;kulupID={no1}">{ad1}</a>'
            f'<a id="c_lblTakim2" href="D.aspx?pageID=28&amp;kulupID={no2}">{ad2}</a>')


def etkinlik(t, baslik, organizasyon):
    return (f"BEGIN:VEVENT\r\nDESCRIPTION:https://x/1\\n{organizasyon}\r\nDTSTART:{t}\r\nSUMMARY:⚽️ {baslik}\r\n"
            "BEGIN:VALARM\r\nDESCRIPTION:uyarı\r\nEND:VALARM\r\nEND:VEVENT\r\n")


class Kaynaklar(unittest.TestCase):
    def test_lig_saati_aciklanan_ve_aciklanmayan_hafta(self):
        self.assertEqual(k.lig_haftasi(hafta_satiri("31.01.2027", "16:00"), 19),
                         Mac("Konyaspor", "Fenerbahçe", "2027-01-31T16:00", "Trendyol Süper Lig", "19. Hafta", "lig"))
        self.assertIsNone(k.lig_haftasi(hafta_satiri("07.02.2027", None), 20))
        self.assertIsNone(k.lig_haftasi(hafta_satiri("07.02.2027", "00:00"), 20))
        with self.assertRaises(k.KaynakHatasi):
            k.lig_haftasi("<html>", 20)

    def test_lig_ertelenen_mac_dahil_oynanmamis_haftalar(self):
        self.assertEqual(k.lig_haftalari(sezon(["2 - 1", " - "] + ["0 - 0"] * 30 + [" - "])), [2, 33])
        with self.assertRaises(k.KaynakHatasi):
            k.lig_haftalari("<html>")

    def test_kupa_tur_basligi_ve_saatsiz_mac(self):
        sayfa = (kupa_satiri("Son 16 Turu Maçları", "12 Ocak 2027 15:30", "1", "A", "2", "B")
                 + kupa_satiri("", "13 Ocak 2027 20:30", "3592", "FENERBAHÇE A.Ş.", "132", "KOCAELİSPOR")
                 + kupa_satiri("5.Tur Maçları", "22 Aralık 2026", "3592", "FENERBAHÇE A.Ş.", "9", "ERZİNCAN"))
        self.assertEqual(k.kupa_coz(sayfa), [Mac("Fenerbahçe", "Kocaelispor", "2027-01-13T20:30",
                                                 "Ziraat Türkiye Kupası", "Son 16 Turu", "kupa")])
        with self.assertRaises(k.KaynakHatasi):
            k.kupa_coz("<html>")

    def test_fotmob_yer_tutucu_ve_kapsam(self):
        metin = "".join([
            etkinlik("20260805T180000Z", "Fenerbahçe - X  (1-0)", "Champions League Qualification"),
            etkinlik("20270105T173000Z", "Trabzonspor - Fenerbahçe", "Super Cup"),
            etkinlik("20270116T160000Z", "Fenerbahçe - Amed Sportif", "Süper Lig"),
            *(etkinlik(f"202611{g:02}T200000Z", "Fenerbahçe - Y", "Champions League") for g in range(1, 8)),
            etkinlik("20270127T200000Z", "Atlético Madrid - Fenerbahçe", "Champions League"),
            etkinlik("20270216T000000Z", "Fenerbahçe - Z", "Champions League"),
            etkinlik("20270310T200000Z", "Z - Fenerbahçe", "Champions League"),
        ])
        son = [(m.baslangic, m.ev, m.organizasyon, m.hafta) for m in k.fotmob_coz(metin) if m.baslangic > "2027"]
        self.assertEqual(son, [
            ("2027-01-05T20:30", "Trabzonspor", "Turkcell Süper Kupa", "Yarı Final"),
            ("2027-01-27T23:00", "Atlético Madrid", "UEFA Şampiyonlar Ligi", "8. Hafta"),
            ("2027-03-10T23:00", "Z", "UEFA Şampiyonlar Ligi", "Son 16 Turu")])

    def test_kanal_yalnizca_futbol_a_takimi(self):
        def mac(no, sport, ev, organizasyon, kanal):
            servis = [{"name": a} for a in kanal] if isinstance(kanal, list) else {"name": kanal}
            return [{"@type": "BroadcastEvent", "broadcastOfEvent": {"@id": no}, "publishedOn": servis},
                    {"@type": "SportsEvent", "@id": no, "sport": sport, "startDate": "2027-01-16T19:00:00+03:00",
                     "homeTeam": {"@id": f"https://s/home/team/{ev}#team"}, "awayTeam": {"@id": "https://s/x#team"},
                     "organizer": {"name": organizasyon}}]
        graf = (mac("v", "Voleybol", "fenerbahce", "TVF Kadinlar 2. Lig", "TVF")
                + mac("k", "Futbol", "fenerbahce-kadin", "Kadın Süper Lig", "TRT Spor")
                + mac("a", "Futbol", "fenerbahce", "Trendyol Süper Lig", ["Bein Sports 1", "TRT 1"]))
        liste = k.kanallar_coz(f'<script type="application/ld+json">{json.dumps({"@graph": graf})}</script>')
        self.assertEqual([(t.hour, kanal) for t, _, kanal in liste], [(19, "beIN SPORTS 1 / TRT 1")])
        lig = Mac("Fenerbahçe", "Amed SF", "2027-01-16T19:00", "Trendyol Süper Lig", "17. Hafta", "lig")
        kupa = Mac("Fenerbahçe", "Amed SF", "2027-01-16T19:00", "Ziraat Türkiye Kupası", "Final", "kupa", "ATV")
        self.assertEqual([m.kanal for m in k.kanal_ekle([lig, kupa], liste)], ["beIN SPORTS 1 / TRT 1", "ATV"])

    def test_bilinmeyen_kulup_adi(self):
        self.assertEqual(k._kulup("999", "MKE ANKARAGÜCÜ A.Ş."), "Mke Ankaragücü")
        self.assertEqual(k._kulup("999", "IĞDIR FK"), "Iğdır FK")


if __name__ == "__main__":
    unittest.main()
