import sys
import unittest
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))
from takvim import ISTANBUL, Mac, birlestir, ics  # noqa: E402

SIMDI = datetime(2027, 1, 1, 12, tzinfo=ISTANBUL)
LIG = Mac("Fenerbahçe", "Gençlerbirliği", "2027-01-23T19:00", "Trendyol Süper Lig", "18. Hafta", "lig", "beIN SPORTS 1")
LIG2 = Mac("Konyaspor", "Fenerbahçe", "2027-01-31T16:00", "Trendyol Süper Lig", "19. Hafta", "lig")
UCL = Mac("Atlético Madrid", "Fenerbahçe", "2027-01-27T23:00", "UEFA Şampiyonlar Ligi", "8. Hafta", "fotmob", "TRT 1")
HEPSI = {"lig": [LIG, LIG2], "fotmob": [UCL]}


def durum(yeni=HEPSI, eski=None, simdi=SIMDI, **kw):
    return birlestir(eski or {}, yeni, simdi, **kw)[0]


class Takvim(unittest.TestCase):
    def test_saat_ve_kanal_degisince_ayni_etkinlik_guncellenir(self):
        d1 = durum()
        d2 = durum({"lig": [replace(LIG, baslangic="2027-01-24T20:00", kanal="beIN SPORTS 2"), LIG2]}, d1,
                   SIMDI + timedelta(hours=1))
        self.assertEqual(d1.keys(), d2.keys())
        k = d2[LIG.uid]
        self.assertEqual((k["seq"], k["baslangic"], k["kanal"]), (1, "2027-01-24T20:00", "beIN SPORTS 2"))
        self.assertGreater(k["degisti"], d1[LIG.uid]["degisti"])
        self.assertEqual(d1[UCL.uid], d2[UCL.uid])

    def test_degisiklik_yoksa_cikti_bayt_bayt_ayni(self):
        d1 = durum()
        self.assertEqual(ics(d1), ics(durum(eski=d1, simdi=SIMDI + timedelta(days=3))))

    def test_okunamayan_kaynagin_maclari_korunur(self):
        d = durum()
        self.assertEqual(d, durum({"fotmob": [UCL]}, d))
        self.assertEqual(d, durum({}, d))

    def test_toplu_kayip_silmez_ve_bildirir(self):
        d = durum()
        sonuc, sorunlar = birlestir(d, {"lig": [], "fotmob": [UCL]}, SIMDI)
        self.assertEqual((sonuc, len(sorunlar)), (d, 1))
        self.assertEqual(list(durum({"lig": [], "fotmob": [UCL]}, d, zorla=True)), [UCL.uid])

    def test_saati_geri_cekilen_mac_silinir_oynanan_mac_kalir(self):
        d = durum()
        self.assertNotIn(LIG.uid, durum({"lig": [LIG2]}, d))
        self.assertIn(LIG.uid, durum({"lig": [LIG2]}, d, SIMDI + timedelta(days=23)))

    def test_gecici_kanal_boslugu_kanali_silmez(self):
        d = durum()
        self.assertEqual(d, durum({"fotmob": [replace(UCL, kanal="")]}, d))

    def test_kimlik_ligde_haftadan_bagimsiz_kupada_tura_bagli(self):
        self.assertEqual(LIG.uid, replace(LIG, hafta="20. Hafta", baslangic="2027-03-01T20:00").uid)
        self.assertNotEqual(UCL.uid, replace(UCL, hafta="Son 16 Turu").uid)

    def test_ics_bicimi(self):
        kupa = Mac("Fenerbahçe", "Kocaelispor", "2027-01-13T20:30", "Ziraat Türkiye Kupası", "Son 16 Turu", "kupa")
        metin = ics(durum(HEPSI | {"kupa": [kupa]}))
        duz = metin.replace("\r\n ", "")
        for parca in ("SUMMARY:⚽ Fenerbahçe - Gençlerbirliği | beIN SPORTS 1\r\n", "DTSTART:20270123T160000Z",
                      "DTEND:20270123T180000Z", "DTSTART:20270127T200000Z",
                      "Organizasyon: Trendyol Süper Lig\\nHafta/Tur: 18. Hafta\\nYayın: beIN SPORTS 1",
                      "⚽ Konyaspor - Fenerbahçe | beIN SPORTS\r\n",
                      "⚽ Fenerbahçe - Kocaelispor | Kanal açıklanmadı\r\n"):
            self.assertIn(parca, duz)
        self.assertEqual(duz.count("BEGIN:VALARM\r\nACTION:DISPLAY\r\nTRIGGER:-PT10M"), 4)
        self.assertTrue(all(len(s.encode()) <= 75 for s in metin.split("\r\n")))


if __name__ == "__main__":
    unittest.main()
