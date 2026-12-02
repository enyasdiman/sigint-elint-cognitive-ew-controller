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

---

## Yasal ve Akademik Kullanım Beyanı (Academic & Regulatory Disclaimer)

Bu yazılım ve donanım tanımlama modelleri **yalnızca akademik araştırma, sinyal işleme algoritmalarının matematiksel doğrulaması ve kapalı devre laboratuvar (kablolu/zayıflatıcılı) testleri** amacıyla geliştirilmiştir. Açık radyo frekans (RF) spektrumunda yetkisiz yayın, karıştırma (jamming) veya aldatma yapılması ulusal ve uluslararası spektrum düzenlemelerine (BTK / 5809 sayılı Elektronik Haberleşme Kanunu, FCC, ETSI) aykırıdır; tüm yasal sorumluluk kullanıcıya aittir.

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında lisanslanmıştır (`Copyright (c) 2026 Eda Nur Yasdıman`).
