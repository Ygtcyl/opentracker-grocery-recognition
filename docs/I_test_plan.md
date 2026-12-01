# OpenTracker – I: Entegrasyon Test Planı

**WBS 4.3 · Sprint 3 · QA sorumlusu: Mert Ali Yılmaz**

## 1. Kapsam

Kamera → YOLO (+ sınıflandırıcı) → back-end → konsol/log → köprü → MySQL → fiş zincirinin bir bütün olarak doğru çalıştığını göstermek.

İki katmanda test yapılır:

| Katman | Nasıl | Sayı |
|---|---|---|
| Otomatik (unit + integration) | `python -m unittest discover -v tests` – sahte tespit, SQLite | 30 test |
| Manuel uçtan uca | Gerçek kamera ve gerçek ürünlerle, aşağıdaki test case'ler | 18 case |

## 2. Test ortamı

- Uygulamanın çalışacağı laptop ve sabitlenmiş kamera (dataset toplarken kullanılan açı).
- MySQL 8, `config.ini`'de `engine = mysql`.
- `models/` altında H'nin çıktıları.
- Her test öncesinde `python -m opentracker check` çalıştırılır, tüm satırlar OK olmalı.
- Test ürünleri: Katalogdan marketten alınabilen ürünler, örneğin elma, muz, portakal, armut, ananas, domates, patates, soğan, salatalık, sivri biber, dolmalık biber, patlıcan, lahana, karnabahar, sarımsak, zencefil.
- Katalog dışı nesneler: telefon, cüzdan, anahtar, barkodlu paketli bir ürün.

## 3. Test case'ler

Her case'te sonuç `docs/I_test_results.csv` dosyasına yazılır. "Gerçek sepet" = kameraya gerçekten gösterilen ürünler.

| ID | Başlık | Adımlar | Beklenen sonuç | Kriter |
|---|---|---|---|---|
| TC-01 | Ön kontrol | `python -m opentracker check` | Tüm satırlar OK | – |
| TC-02 | Tek ürün | Uygulamayı başlat, 1 elmayı tezgâha koy | 3 sn içinde konsolda `Elma x1 9.00`; toplam 9.00 | SC2 |
| TC-03 | Aynı üründen birden fazla | 3 muzu aynı anda koy | `Muz` 3 kez sayılır, sepette x3 | SC1 |
| TC-04 | Karışık sepet | 5 farklı ürünü birlikte koy | Her ürün bir kez, doğru adla | SC1 |
| TC-05 | Sırayla ekleme | Ürünleri 3–4 sn arayla tek tek ekle | Ara toplam her eklemede doğru artar | SC2 |
| TC-06 | Katalog dışı nesne | Telefon ve cüzdanı göster | Ücretlendirilmez (J'de "unknown" olarak işaretlenecek) | SC4 |
| TC-07 | Uzun bekleme | 1 ürünü 30 sn kadrajda tut | Yalnızca 1 kez sayılır | SC3 |
| TC-08 | Çıkıp geri girme | Ürünü kadrajdan çıkar, 3 sn sonra geri koy | **Bilinen sınırlama:** iki kez sayılabilir. Gözlemi kaydet, J'de çözülecek | SC3 |
| TC-09 | Üst üste / temas eden | 3 ürünü birbirine değecek şekilde koy | Hepsi ayrı ayrı sayılır | SC1 |
| TC-10 | Işık koşulları | TC-04'ü loş ışıkta ve güçlü ışıkta tekrarla | Sonuçlar TC-04 ile aynı | SC1 |
| TC-11 | Elde tutma | Ürünü elde tutarak kameraya göster | Doğru ürün, bir kez | SC1 |
| TC-12 | Fiş doğruluğu | TC-04 sepetiyle C'ye bas | Fiş = konsol = gerçek sepet (ad, adet, birim, toplam) | SC3 |
| TC-13 | Veritabanı kaydı | TC-12'den sonra `checkout_session` ve `session_item` tablolarına bak | Kalemler ve toplam fişle aynı, durum `RECEIPT_PRINTED` | SC3 |
| TC-14 | Ardışık iki müşteri | Sepet A → C → sepet B → C | İki ayrı fiş, ürünler karışmaz | SC3 |
| TC-15 | Boş oturum | Ürün koymadan C'ye bas | Fiş üretilmez, uyarı yazar | – |
| TC-16 | Kesinti | Ürün ekle, uygulamayı Görev Yöneticisi'nden zorla kapat, sonra `python -m opentracker bridge logs/<son log>` çalıştır | Köprü "SESSION_END yok" hatasıyla **reddeder**, yanlış fiş çıkmaz | SC3 |
| TC-17 | Süre | Tüm testlerden sonra `logs/performance.csv` dosyasına bak | Her oturumda `max_delay_s` < 3 | SC2 |
| TC-18 | Canlı doğruluk | Her üründen 1 adet, her biri 5 farklı konum/açıyla. Toplam gösterim sayısı ve doğru tanınanlar sayılır | Doğru / toplam ≥ %85 | SC1 |

> **TC-18 notu:** H'deki %98–99 sonuçları, eğitimle aynı dataset'ten gelen val/test görüntülerine ait. TC-18, sistemin gerçek kamera ve gerçek ürünlerle ölçülen doğruluğudur. Teknik dokümanda iki sonuç ayrı ayrı raporlanmalı.

## 4. İzlenebilirlik (başarı kriterleri → test)

| Başarı kriteri (Charter) | Test case'ler |
|---|---|
| SC1 – En az %85 doğru sınıflandırma | H `evaluation_val.md`, TC-03, 04, 09, 10, 11, **18** |
| SC2 – Konsol çıktısı 3 sn içinde | TC-02, 05, **17**, `test_speed_criterion_recorded` |
| SC3 – %100 doğru fiş | TC-07, 12, 13, 14, 16, `test_end_to_end_receipt` |
| SC4 – Katalog dışı → "unknown" | TC-06 (J'de tamamlanacak) |
| SC5 – Kaynak kullanımı optimizasyonu | `performance.csv` (K için başlangıç ölçümü) |

## 5. Hata takibi

- Her başarısız case için GitHub'da bir **Issue** açılır. Etiketler: `bug`, `sprint-3`, `I`.
- İçerik: test ID'si, adımlar, beklenen ve gözlenen sonuç, ekran görüntüsü, ilgili `logs/` dosyası.
- Öncelik:
  - **P1:** Yanlış fiş veya çökme. Merge'den önce düzeltilir.
  - **P2:** Yanlış tanıma. H'de iyileştirilir.
  - **P3:** Görsel veya küçük sorunlar.
- Düzeltmeden sonra ilgili case yeniden koşulur ve sonuç CSV'ye yeni bir satır olarak eklenir.

## 6. Tamamlanma kriteri

- 30 otomatik test geçiyor.
- TC-01…TC-18 en az bir kez koşulmuş. TC-08 hariç tümü PASS, P1 hata kalmamış.
- `I_test_results.csv` ve `performance.csv` GitHub'a yüklenmiş. Bu dosyalar Sprint 3 review'da ve teknik dokümanın test bölümünde kullanılır.
