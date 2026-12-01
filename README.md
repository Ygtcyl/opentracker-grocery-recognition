# OpenTracker

Barkodsuz ürünleri (meyve, sebze) kamerayla tanıyan self-checkout asistanı. Her ürün sayılır, ad/adet/fiyat konsola yazılır. Oturum kapanınca log'dan fiş üretilir ve kayıt MySQL'e girer.

Bu klasör **G (back-end), H (ML) ve I (entegrasyon)** iş paketlerinin birleşik halidir. GitHub reposu bu yapıyla kurulabilir.

```
Kamera ─▶ YOLO26 + ByteTrack ─▶ (güven düşükse) scikit-learn ikinci kontrol
                 │
                 ▼  Detection(track_id, label, conf)
        CheckoutController ─▶ CheckoutBackend ─▶ konsol + logs/<oturum>.log
                 │ C tuşu / oturum sonu
                 ▼
             Köprü ─▶ log doğrulama ─▶ MySQL ─▶ Jasper PDF / metin fiş
```

## Klasör yapısı

| Klasör | İçerik | Paket |
|---|---|---|
| `opentracker/` | `db`, `logformat`, `backend`, `bridge`, `detector`, `controller`, `app`, CLI | G + I |
| `otml/` | Dataset okuma, özellik çıkarımı, ikinci kontrol, metrikler | H |
| `tools/` | Dataset kontrolü, YOLO ve sınıflandırıcı eğitimi, değerlendirme, katalog üretimi | H |
| `sql/`, `jasper/` | MySQL şeması, fiş şablonu ve sorgusu | G |
| `data/catalog.csv` | 23 sınıflık katalog (Türkçe ad, kategori, taslak fiyat) | E/G |
| `models/` | H'nin çıktıları: `opentracker_yolo.pt`, `second_check.joblib` (gitignore) | H |
| `tests/` | 30 otomatik test | G + H + I |
| `docs/` | I test planı ve sonuç şablonu | I |

## Kurulum (bir kez)

```bash
pip install -r requirements.txt
cp config.example.ini config.ini            # MySQL şifresini girin
python -m opentracker init-db
python -m opentracker load-catalog data/catalog.csv
```

Colab'daki `H_results/models/` içindeki iki dosyayı projenin `models/` klasörüne kopyalayın. Ardından:

```bash
python -m opentracker check                 # DB, katalog, model, kamera → hepsi OK olmalı
```

## Çalıştırma

```bash
python -m opentracker run                   # kamera (config.ini → [camera] source)
python -m opentracker run --source test.mp4 # video dosyasıyla
```

Pencerede **C** veya **SPACE** oturumu kapatır: fiş konsola ve `receipts/` klasörüne yazılır, yeni oturum otomatik başlar. **Q** çıkıştır, açık oturum varsa önce fişi üretir.

**Model olmadan deneme (sahte tespit):**

```bash
python -m opentracker simulate apple "Green Chili" "dragon fruit" --bridge
```

## I'de neler eklendi

- **`detector.py`:** YOLO takibi. Güven 0.70'in altındaysa H'nin sınıflandırıcısına sorulur.
- **`controller.py`:** Oturum yönetimi (başlat → tespitleri işle → kapat → köprü → fiş). Kamera kodundan ayrı tutulduğu için uçtan uca test edilebiliyor.
- **`app.py`:** Kamera penceresi. Sepet, toplam ve FPS ekranda görünür.
- **Oy çokluğu:** Bir nesnenin etiketi kareler arasında titreyebiliyor (ör. elma/armut). Artık her kare bir oy sayılıyor ve ürün en çok oy alan etiketle sayılıyor.
- **Süre ölçümü:** Her ürün için "ilk görülme → konsola yazılma" süresi ve kare başına çıkarım süresi ölçülüyor. Sonuçlar oturum başına `logs/performance.csv` dosyasına yazılıyor. Bu, Kriter 2'nin kanıtı ve K'deki optimizasyonun başlangıç ölçümü.
- **`check` komutu:** Model sınıfları ile katalog anahtarlarının birebir uyduğunu da kontrol ediyor. Katalogda olmayan bir sınıf ücretlendirilemez.
- **Oturum kodu:** Milisaniye eklendi. C'ye basınca yeni oturum aynı saniyede başlarsa çakışma olmuyor.
- **`clf_override = 0.90`:** H'nin test değerlendirmesinde 0.80 eşiği doğruluğu biraz düşürmüştü, eşik yükseltildi.

## Testler

```bash
python -m unittest discover -v tests
```

| Dosya | Kapsam |
|---|---|
| `test_backend_bridge.py` (11) | G: katalog, log formatı, sayma, köprü, kurcalanmış/kapanmamış log |
| `test_h.py` (10) | H: dataset, sınıf birleştirme, sınıflandırıcı, karar kuralı, metrikler |
| `test_integration.py` (9) | I: katalog–model uyumu, uçtan uca fiş, oy çokluğu, ardışık oturumlar, boş oturum, süre kaydı, sahte dedektörle kamera döngüsü |

Manuel uçtan uca testler için `docs/I_test_plan.md` (18 test case + izlenebilirlik matrisi), sonuçlar için `docs/I_test_results.csv`.

## Bilinen sınırlamalar → Sprint 4

| Sınırlama | İş paketi |
|---|---|
| Katalog dışı nesneler sessizce yok sayılıyor | J – unknown-object |
| Kadrajdan çıkıp geri giren ürün yeni takip ID'si alıp iki kez sayılabilir | J – çakışma çözümü |
| İkinci kontrolün "uncertain" kararları şimdilik YOLO etiketiyle sayılıyor | J |
| H'deki doğruluk, eğitimle aynı dataset'ten gelen val/test görüntülerinde ölçüldü | Ayrı test dataset'i + TC-18 |
| Kaynak kullanımı ölçülüyor ama henüz optimize edilmedi | K |
