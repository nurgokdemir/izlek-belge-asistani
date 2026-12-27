# Bileşenler ve kaynaklar

İzlek'in arayüzü, simgeleri ve örnek belge metinleri bu proje için hazırlandı. Örnek belgelerdeki kayıtlar kurgusaldır. Uygulama çalışırken dışarıdan yazı tipi, betik veya model çağırmaz.

| Bileşen | Kaynak ve dağıtım bilgisi |
|---|---|
| Yerel model servisi | [Ollama](https://github.com/ollama/ollama) sistemde ayrıca kurulur. Compose sürümü ayrı bir hizmet kullanır. |
| Sohbet ve belge araması | [Qwen2.5 1.5B](https://ollama.com/library/qwen2.5:1.5b) ve [Nomic Embed Text](https://ollama.com/library/nomic-embed-text) Ollama üzerinden ayrıca indirilir. Bu iki modelin ağırlıkları arşivlere dahil edilmez. |
| Tek rakam tanıma | [MNIST](https://storage.googleapis.com/tensorflow/tf-keras-datasets/mnist.npz) eğitim kümesindeki 60.000 örnekle bu proje için eğitilen ağ. Ağırlıklar `models/digits.npz` içinde. Eğitimde PyTorch, çalıştırmada NumPy kullanıldı. Veri kümesi arşive dahil edilmedi. |
| Türkçe ve İngilizce OCR | [Tesseract tessdata_fast](https://github.com/tesseract-ocr/tessdata_fast), tur.traineddata ve eng.traineddata. [Apache 2.0](models/LICENSE) |
| Eski arama deneyleri | [Sentence Transformers paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2) ve [Xenova ONNX dönüşümü](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900). Temel modelin lisansı Apache 2.0. Bu önceki karşılaştırma modeli Windows paketinde yer almaz. Kaynak dağıtımındaki [betik](scripts/fetch_model.py) bunların sabit sürümünü ve SHA-256 değerlerini tanımlar. |
| Arayüz | [Manrope](https://github.com/google/fonts/tree/main/ofl/manrope) ve [Source Serif 4](https://github.com/google/fonts/tree/main/ofl/sourceserif4). [Manrope lisansı](izlek/static/fonts/Manrope-OFL.txt) ve [Source Serif lisansı](izlek/static/fonts/SourceSerif4-OFL.txt) |
| PDF ve görüntü işleme | [pypdfium2 / PDFium](https://github.com/pypdfium2-team/pypdfium2), [Pillow](https://github.com/python-pillow/Pillow), [tesserocr](https://github.com/sirfz/tesserocr). Taşınabilir sürüm paket içi lisans ve üçüncü taraf bildirimlerini taşır. |
| Yerel sunucu | [Flask](https://github.com/pallets/flask) ve [Waitress](https://github.com/Pylons/waitress) |
| Windows çalışma ortamı | [CPython 3.12.10 Windows x64 gömülü dağıtımı](https://www.python.org/downloads/release/python-31210/), NumPy ve gerekli çalışma zamanı dosyaları. Lisanslar taşınabilir arşivde `python/LICENSE.txt`, `site/*.dist-info` altındadır. Apache 2.0 metni için [lisans kopyasına](models/LICENSE) bakın. |

## OCR dosyaları

| Dosya | SHA-256 |
|---|---|
| eng.traineddata | `7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2` |
| tur.traineddata | `7393381111e1152420fc4092cb44eef4237580d21b92bf30d7d221aad192c6b7` |

Demo gerçek uygulama üzerinde kaydedilmiş tarayıcı akışlarından oluşur. Türkçe anlatım için Windows'un Microsoft Tolga yapay sesi kullanıldı. Video ve altyazılar FFmpeg ile birleştirildi. Bu araçlar uygulamayı çalıştırmak için gerekmez.

Web + Qwen, seçime göre [DuckDuckGo](https://lite.duckduckgo.com/), [Google Haberler](https://news.google.com/), [SerpApi üzerinden Google](https://serpapi.com/search-api) veya Vikipedi kullanır. Bunlar harici hizmetlerdir. Sonuçların ve sayfaların kullanım koşulları ilgili sağlayıcılara ve yayıncılara aittir. Sayfa metinleri ve API anahtarları dağıtım paketinde yer almaz.

[Türkçe Vikipedi](https://tr.wikipedia.org/) ve [İngilizce Vikipedi](https://en.wikipedia.org/) kaynaklı sonuçlarda ilgili makalenin bağlantısı yanıtla birlikte gösterilir. Makalelerin yazarları sayfanın geçmişinde listelenir. Metinlerin genel lisansı [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) olup ilgili sayfadaki koşullar geçerlidir. Yerel modelin ürettiği açıklama ve çeviriler değişiklik içerebilir.
