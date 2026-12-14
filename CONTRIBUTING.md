# OpenTracker – Çalışma Kuralları

Bu kurallar Sprint 4'ten itibaren geçerlidir. Amaç: her işin kimin tarafından yapıldığı, kimin incelediği ve hangi gereksinimi karşıladığı GitHub'da görünsün.

## 1. Akış

```
Issue (sahibi atanmış) → kendi branch'in → commit'ler → Pull Request → inceleme (1 onay) → CI yeşil → merge → Issue kapanır
```

1. **Her iş bir Issue'dur.** Issue'da sahibi (Assignee), milestone (`Sprint 4 – …`), WBS etiketi (`J`, `K`, `L`, `M`, `I`, `N`) ve ilgili gereksinim (FR/NFR/TC) bulunur.
2. **`main`'e doğrudan push yapılmaz.** Herkes işini kendi branch'inde yapar ve kendi hesabıyla commit'ler.
3. **Pull Request** açıklamasına `Closes #<issue no>` yazılır; şablon doldurulur.
4. **İnceleme:** PR'ı işin sahibi dışındaki biri inceler ve onaylar. Issue'da yazan "İnceleyen" kişi önceliklidir.
5. **Merge:** 1 onay + CI'da testler yeşil. Merge'ü PR'ın sahibi yapar (*squash* değil, *merge commit* — kimin ne yaptığı geçmişte kalsın).

## 2. Branch adları

```
feat/<wbs>-<kısa-ad>     ör. feat/J-unknown-backend, feat/K-resource-monitor
fix/<issue no>-<kısa-ad> ör. fix/27-double-count
test/<kısa-ad>           ör. test/manual-tc-run
docs/<kısa-ad>           ör. docs/tech-doc-v1.1
```

## 3. Commit mesajları

Kısa, emir kipinde, issue numarasıyla:

```
J: UNKNOWN log olayı eklendi (#3)
K: performance.csv'ye CPU ve bellek sütunları (#7)
```

Her kişi kendi bilgisayarında kendi kimliğiyle commit'ler:

```bash
git config user.name  "Ad Soyad"
git config user.email "github-hesabınızdaki e-posta"
```

## 4. Definition of Done (proje planı §3.1)

Bir iş ancak şunların hepsi sağlanınca **Done** sayılır:

- [ ] Kabul kriterleri karşılandı (Issue'daki liste).
- [ ] Yeni/değişen davranış için otomatik test eklendi ya da manuel test sonucu `docs/I_test_results.csv`'ye yazıldı.
- [ ] `python -m unittest discover -v tests` yerelde ve CI'da geçiyor.
- [ ] Başka bir üye inceledi ve onayladı.
- [ ] `main`'e merge edildi, Issue kapandı.
- [ ] Gerekiyorsa README / teknik doküman güncellendi.

## 5. Hata takibi (teknik doküman §5.3)

Başarısız her test için **Bug** şablonuyla Issue açılır: test ID'si, adımlar, beklenen/gözlenen sonuç, ilgili `logs/` dosyası.

| Öncelik | Anlamı | Kural |
|---|---|---|
| `P1` | Yanlış fiş veya çökme | Açık P1 varken hiçbir PR merge edilmez |
| `P2` | Yanlış tanıma | Sprint içinde ML tarafında ele alınır |
| `P3` | Görsel / küçük | Zaman kalırsa |

Düzeltme PR'ı birleşince testi koşan kişi testi yeniden koşar ve Issue'yu kapatır.

## 6. Kod incelemesinde bakılacaklar

- Doğruluk: fiş toplamı, sayım, log biçimi bozuluyor mu?
- Test: değişiklik bir testle korunuyor mu?
- Gizlilik (NFR-07): görüntü, video veya yüz kaydediliyor mu? Kaydedilmemeli.
- Sırlar: `config.ini`, şifre, model dosyaları commit'lenmemeli.
- Okunabilirlik: fonksiyon ve değişken adları anlaşılır mı?

## 7. İletişim

- Günlük 15 dk stand-up: Microsoft Teams (Yiğit).
- Teknik tartışma: ilgili Issue veya PR yorumlarında — kararlar orada kalsın.
- Sprint review / retrospektif notları: `docs/sprint-notes/`.
