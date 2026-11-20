# Proje Raporu 02: SIGINT / ELINT Ayrıştırma ve Bilişsel Elektronik Harp (Cognitive EW)

## 1. Geliştirme Amacı ve Problem Tanımı
Gerçek harekât ortamında bir EH (EW) alıcısı tek bir temiz radar değil; farklı frekans, darbe genişliği (PW), darbe tekrarlama aralığı (PRI) ve darbe içi modülasyona (MOP) sahip onlarca radarın üst üste binmiş darbelerini aynı anda görür. Bir DRFM karıştırıcısının "kör" çalışmak yerine en yüksek öncelikli tehdidi (ör. Atış Kontrol Radarı) milisaniyeler içinde tanıyıp ona özel tekniği (`RGPO_VGPO`, `ISRJ`, `FALSE_TARGETS`) seçebilmesi gerekir.

## 2. Repo İçeriği ve İşleme Hattı
1. `src/aegis_sigint/pulse_detector.py`:
   - Medyan tabanlı gürbüz gürültü tabanı kestirimiyle kör darbe tespiti.
   - `PDW` çıkarımı: `TOA`, `PW`, `RF`, `PA`.
   - Darbe içi MOP sınıflandırıcı: Anlık frekans doğrusal regresyonu ($R^2$ + bant genişliği) ve $\pi$-radyan faz sıçrama sayımıyla `LFM_UP`, `LFM_DOWN`, `BPSK_BARKER`, `CW` ayrımı.
2. `src/aegis_sigint/deinterleaver.py`:
   - RF/PW ön kümeleme + çok seviyeli ($k=1,2,3$) **SDIF (Sequential Difference Histogram)** ile kayıp darbelere dayanıklı emitter ayrıştırma.
3. `src/aegis_sigint/threat_library.py`:
   - Ağırlıklı skorlama (RF %30, PRI %30, PW %20, MOP %20) ile Tehdit Kütüphanesi eşleştirme ve `CognitiveEWController` ile kapalı döngü `ECMCommand` üretimi.

## 3. Doğrulama Sonuçları (3 Eşzamanlı X-Band Radarı, SNR = 16 dB)
| Öncelik | Emitter | Tehdit Eşleşmesi | Güven | RF (GHz) | PRI (us) | PW (us) | MOP | Otomatik ECM |
|---|---|---|---|---|---|---|---|---|
| **P1** | EM-01 | AEGIS-XBand-FireControl | `1.00` | `10.0000` | `200.0` | `10.0` | `LFM_UP` | `RGPO_VGPO` |
| **P2** | EM-02 | Barker-Airborne-Interceptor | `1.00` | `10.0140` | `130.0` | `6.5` | `BPSK_BARKER` | `ISRJ` |
| **P3** | EM-03 | CW-Maritime-Surveillance | `1.00` | `9.9850` | `340.0` | `4.0` | `CW` | `FALSE_TARGETS` |
