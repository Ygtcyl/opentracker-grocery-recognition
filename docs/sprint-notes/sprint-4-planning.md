# Sprint 4 – Planlama Notları

**Tarih:** 14 Aralık 2026 · **Sprint:** 09–24 Aralık · **Scrum Master:** Yiğit Çaylı
**Sprint hedefi:** Bilinmeyen nesne seçeneği, çift sayımın önlenmesi, kaynak kullanımının ölçülüp azaltılması, public test, TC-01…TC-18'in tamamının koşulması.

## Sprint 3'ten devreden durum (1 Aralık commit'i)

| Konu | Durum |
|---|---|
| Uçtan uca zincir (kamera → konsol → log → köprü → DB → fiş) | Çalışıyor, 1 Ara kamera oturumu |
| Otomatik testler | 30 / 30 geçiyor |
| SC2 – konsola süre | Maks. 1,25 sn, ort. 0,40 sn (hedef < 3 sn) |
| FR-12 bilinmeyen nesne, FR-13 çift sayım | Yapılmadı (J) |
| FR-10 MySQL, FR-11 Jasper PDF | SQLite ve metin fişle doğrulandı; MySQL ve Jasper bekliyor |
| SC1 – doğruluk | %98–99 ama yalnızca 8 meyve sınıfı, eğitim dataset'inden; ekip kamerasıyla ölçüm yok |
| Manuel testler | TC-05, 12, 13, 17 kısmen; diğerleri koşulmadı, `I_test_results.csv` boş |
| Kod incelemesi (NFR-07) | Yapılmadı |

## Süreç değişikliği (retrospektif kararı)

Sprint 3'te tüm kod tek commit'le `main`'e eklendi; inceleme ve katkı izi kalmadı. Sprint 4'ten itibaren `CONTRIBUTING.md` geçerli: her iş bir Issue, herkes kendi branch'i ve hesabıyla çalışır, PR + 1 onay + CI yeşil olmadan merge yok.

## Sprint backlog

| Issue | Görev | Sahibi | İnceleyen | WBS / Gereksinim | Bitiş |
|---|---|---|---|---|---|
| #2 | Bilinmeyen nesne – karar tarafı | Harun İlker Kaya | Civancan Aktaş | J · FR-12, NFR-04 | 17 Ara |
| #3 | Bilinmeyen nesne – back-end, log, DB, fiş, ekran | Mert Önder | Harun İlker Kaya | J · FR-12, UC-03 | 17 Ara |
| #4 | Kadrajdan çıkıp geri giren ürünün çift sayılmaması | Civancan Aktaş | Mert Önder | J · FR-13 | 17 Ara |
| #5 | MySQL üzerinde doğrulama | Mert Önder | Mert Ali Maden | I · FR-10 | 16 Ara |
| #6 | Jasper PDF fişin tamamlanması | Mert Önder | Yiğit Çaylı | I · FR-11 | 18 Ara |
| #7 | ML borcu: sebze sınıfları, false positive, kamera test seti | Civancan Aktaş (+ Harun) | Harun İlker Kaya | H/I · NFR-01, ML-03, TC-18 | 18 Ara |
| #8 | Kaynak ölçümü ve grafikler | Mert Ali Maden | Civancan Aktaş | K · NFR-06, SC6 | 19 Ara |
| #9 | Optimizasyon denemeleri | Harun İlker Kaya | Mert Ali Maden | K · R2 | 19 Ara |
| #10 | Manuel testler TC-01…TC-18 | Mert Ali Maden | Yiğit Çaylı | I · §5.4 | 19 Ara (J sonrası tekrar 21 Ara) |
| #11 | Geriye dönük kod incelemesi | Herkes | – | NFR-07 | 16 Ara |
| #12 | Public test hazırlığı | Yiğit Çaylı | Mert Ali Maden | L · R3 | 17 Ara |
| #13 | Public test ve geri bildirim analizi | Mert Ali Maden (+ Yiğit) | – | M · SC5 | 21 Ara |
| #14 | Doküman düzeltmeleri (teknik doküman v1.1, README) | Mert Ali Maden | Yiğit Çaylı | N | 22 Ara |
| #15 | Repo süreci (bu PR) | Yiğit Çaylı | – | 1.4 | 14 Ara |

## Takvim

| Tarih | İş |
|---|---|
| 14 Ara (Pzt) | Sprint planlama, repo süreci, Issue'lar |
| 15–17 Ara | J (#2–#4), MySQL (#5), kod incelemesi (#11), public test hazırlığı (#12) |
| 18–19 Ara | K (#8–#9), Jasper (#6), ML borcu (#7), manuel testler (#10) |
| 20 Ara (Cmt) | Yedek gün (risk R5) |
| 21 Ara (Pzt) | Public test (#13), J sonrası regresyon testleri |
| 22 Ara (Sal) | Final sunumu · Sprint review |
| 22–24 Ara | Closure report, retrospektif |
| 25 Ara (Cum) 21:00 | SABİS teslimi |

## Riskler (bu sprint)

| Risk | Önlem |
|---|---|
| R5 – takvim (tampon 1 gün, sunum 22 Ara) | J işleri paralel; 20 Ara yedek; #6 Jasper 18 Ara akşamına kadar bitmezse metin fiş + değişiklik kaydı |
| R3 – public test katılımcısı | #12'de 17 Ara'ya kadar en az 8 kişi listesi; sınıf arkadaşları yedek |
| R1 – gerçek kamerada doğruluk < %85 | #7'de TC-18 sonucu düşükse kataloğu iyi tanınan ürünlere daraltma (plan R1) |
| R6 – üye müsait değil | Her işin bir inceleyeni var; inceleyen yedek sahibi olur |
