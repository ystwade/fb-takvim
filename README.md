# Fenerbahçe maç takvimi

Fenerbahçe A takımının saati açıklanmış maçlarını abone olunabilir bir takvim olarak yayınlar.
GitHub Actions kaynakları günde dört kez okur, `fenerbahce.ics` dosyasını GitHub Pages'ta günceller.

| Bilgi | Kaynak |
|---|---|
| Süper Lig, Türkiye Kupası | TFF fikstür sayfaları |
| UEFA kupaları, Süper Kupa | FotMob'un herkese açık takvim akışı |
| Yayın kanalı | sporekrani.com; listelenmemişse yayın hakkı sahibinin adı |

- Saati açıklanmayan maç eklenmez. Saat veya kanal değişirse aynı etkinlik güncellenir.
- Bir kaynak okunamazsa o kaynağın bilinen maçları korunur ve iş başarısız olur; GitHub bunu e-postayla bildirir.
- Bir kaynağın bilinen gelecek maçlarının hepsi (en az iki maç) birden kaybolursa silinmez. Kayıp gerçekse
  Actions > Takvimi güncelle > Run workflow ekranında "Toplu kayıp korumasını bu sefer atla" seçilir.
- Kanalı hiçbir kaynakta olmayan maç için `data/elle_kanal.json` dosyasına `"2027-01-05": "ATV"` biçiminde satır eklenir.
  sporekrani.com kanalı listelediğinde onun bilgisi geçerli olur.

## Kurulum

1. Depo herkese açık olmalı (ücretsiz hesapta Pages bunu gerektirir).
2. Settings > Pages > Source: **GitHub Actions**.
3. Actions > Takvimi güncelle > **Run workflow**.

## Çalıştırma

    python3 -m unittest discover -s tests
    python3 guncelle.py

Python 3.11+ yeterli, ek paket gerekmez.
