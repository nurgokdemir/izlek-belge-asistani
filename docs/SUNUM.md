# İzlek · Teknik sunum ve demo rehberi

İzlek’in temel işlevi, bir belgeye soru sorduğunuzda yanıtı kontrol edebileceğiniz sayfayı da göstermektir. Önce [kurulumu](../README.md) tamamlayın. Model göstergesine bakın ve **Yalnız belge** modunda başlayın.

## Canlı gösterim

| Adım | İşlem | Kontrol edilecek nokta |
| --- | --- | --- |
| 1 | **Örnekle dene** ile etkinlik programını açın. “Bu belge neyle alakalı?” diye sorun. | Başlık Kıyı Atölyesi ile ilgili olmalı. |
| 2 | “Öğrenci bileti ne kadar?” ve “Peki ya tam bilet?” diye sorun. | 250 TL ve 450 TL. Kaynaktan ikinci sayfadaki tabloya gidin. |
| 3 | “İki öğrenci toplam kaç lira öder?” diye sorun. | Birim fiyatın hangi satırdan geldiğini ve 2 × 250 TL hesabını gösterin. |
| 4 | “Öğle yemeğinde ne servis edilecek?” diye sorun. | Menü yok. Beklenen davranış, kaynak göstermeden bilginin yetersiz olduğunu söylemek. |
| 5 | **+** ile [İngilizce görseli](../examples/Field-Notes.png) ekleyin. Önizlemeyi açın. | Görüntü ile okunan metni karşılaştırın. **×** ile eki kaldırıp yeniden ekleyin. |
| 6 | Kapsamı görselle sınırlayın. “Where is the collection point?” diye sorun. | Pier 7, North Gate. Yanıtın kaynağı görsel olmalı. |
| 7 | [Taranmış PDF'yi](../examples/Tarama.pdf) ekleyin ve seçin. “What is the archive access code?” diye sorun. | OCR metnindeki 7316 ile yanıtı karşılaştırın. |
| 8 | Aynı soruyu yalnızca etkinlik programı seçiliyken sorun. | Sistem başka belgedeki kodu taşımamalı. |

Modelin cümleleri tekrarlarda farklı olabilir. [Kayıtlı tanıtım](izlek-demo.mp4) için Türkçe [altyazılar](izlek-demo.srt) da mevcut.

## Bir isteğin izlediği yol

```mermaid
flowchart TD
    UI["Tarayıcı · localhost:8765"] -->|Dosya| API["Flask ve Waitress"]
    API -->|Metin PDF| P[PDFium]
    API -->|Tarama veya görüntü| O["Tesseract · Türkçe ve İngilizce"]
    API -->|İzole rakam adayı| D["Tek rakam sınıflandırıcısı"]
    P --> I["Sayfa metni ve geçici dizin"]
    O --> I
    D --> I
    I --> E["nomic-embed-text · yerel Ollama"]
    UI -->|Soru ve seçili dosyalar| R["Sözcük ve vektör araması"]
    E --> R
    R --> Q["Qwen2.5 1.5B · yerel Ollama"]
    Q --> V["Satır, değer ve birim denetimi"]
    I --> V
    V --> A["Kaynaklı yanıt veya yetersiz bilgi"]
```

- **Neden yerel model?** Anahtarsız kullanım ve belgelerin yerelde kalması öncelikliydi. Küçük bir model işlemcide de çalıştı. Uzun bağlam ve teknik çevirilerde kalite sınırlı kaldı.
- **Neden iki arama yöntemi?** Belgedeki seri numarasını sözcükler iyi ayırt eder. Aynı konuyu farklı biçimde ifade eden sorularda vektörler ek sinyal sağlar. İki puan, dosya ve sayfa bilgileri korunarak birleştirilir.
- **Neden ayrı vektör veritabanı yok?** Her oturumda en fazla 10 belge bulunur. Bellekteki küçük matris bu kapsamda yeterli. Birden fazla sunucu sürecinde ortak depolama, erişim denetimi ve silme politikası gerekir.
- **Bir alıntı doğru yanıtı kanıtlar mı?** Alıntı çıkarılan metinden gelir. OCR bir rakamı yanlış okuduğunda model aynı hatayı aktarabilir. Tutarları, tarihleri ve kodları özgün sayfa ile karşılaştırın.
- **Model kapalıysa ne olur?** Model göstergesi bağlantı veya kurulum hatasını belirtir. Embedding ve sohbet istekleri ayrı çalışır. Bir işlemin başarısız olması, belgede bilgi bulunmadığı anlamına gelmez.
- **Web nasıl ayrılır?** Genel bilgi ve Web + Qwen isteğe bağlıdır. Web için kullanıcı her arama ifadesini görür ve onaylar. Bu modların yanıtları belge kanıtı sayılmaz.

## Değerlendirmede hangi kanıt nerede?

| İstenen | İnceleme noktası |
| --- | --- |
| PDF, JPG, PNG ve iki dil | [Örnekler](../examples), [okuma kodu](../izlek/extract.py) |
| Doğal dil, özet, takip soruları | [Arama](../izlek/retrieval.py), [model bağlantısı](../izlek/ollama.py), [canlı test](../scripts/live_ollama.py) |
| Belge dışı sorular ve hatalar | [Denetim](../izlek/grounded.py), [testler ve başarısız örnekler](../TESTING.md) |
| Kullanılabilirlik | [Dosya ekleme testi](../scripts/attachments.cjs), [mod testi](../scripts/modes.cjs) |
| Kararlar, denemeler ve sınırlar | [Günlük](../DEVLOG.md), [sürüm karşılaştırması](benchmarks/Izlek-Karsilastirma.md) |
| Kurulum ve yeniden çalıştırma | [README](../README.md), [otomatik kontroller](../.github/workflows/test.yml), [ölçüm betikleri](../benchmarks) |

## Sonraki ölçüm

Gerçek telefon kamerasıyla çekilmiş, geliştirmede görülmemiş belgelerde ayrı bir değerlendirme yapın. Okuma, doğru sayfayı seçme, cevabın anlamı ve ret kararını ayrı puanlayın. Özellikle benzer tarihleri, tutarları, birbiriyle çelişen sayfaları ve düşük kontrastlı rakamları inceleyin. Bu ayrım hangi hatayı OCR, hangi hatayı model veya doğrulama katmanının ürettiğini gösterir.
