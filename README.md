# 02 — SIGINT / ELINT Deinterleaver & Cognitive EW Controller

**Wideband Blind Pulse Detection, PDW Extraction, Intra-Pulse MOP Classification, SDIF Deinterleaving & Closed-Loop DRFM Tasking**

Bu proje, yoğun çoklu-radar (dense multi-emitter) RF ortamında geniş bantlı ham IQ akışını kör olarak dinleyen, her darbenin **PDW (Pulse Descriptor Word)** ve darbe içi modülasyon (MOP: `LFM_UP`, `LFM_DOWN`, `BPSK_BARKER`, `CW`) imzasını çıkaran, **SDIF (Sequential Difference Histogram)** ile iç içe geçmiş radarları ayrıştıran ve tehdit önceliğine göre DRFM'e otomatik karşı tedbir komutu gönderen bir **Bilişsel Elektronik Destek (Cognitive ESM)** motorudur.

## Görsel Çıktı
![SIGINT ELINT Cognitive EW Dashboard](assets/phase2_sigint_elint_dashboard.png)

## Hızlı Başlangıç
```powershell
pip install -r requirements.txt
python -m unittest discover -s tests -v
python demo.py
```

## Detaylı Mühendislik Raporu
Algoritmik tasarım ve çoklu-radar test sonuçları için bkz: [docs/PROJECT_REPORT.md](docs/PROJECT_REPORT.md).
