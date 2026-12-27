# İzlek · Aynı 50 belgede sürüm karşılaştırması

Bu tabloda her iki sütun da aynı 100 soruyu kapsıyor. İlk sütun a3f03ce sürümünün 1.000 soruluk ölçümünden alındı. İkinci sütun teslim sürümünde yeni HTTP istekleriyle ölçüldü.

| Küme | İlk sürüm | Teslim sürümü |
| --- | ---: | ---: |
| Tüm sorular | 54/100 (%54,0) | 89/100 (%89,0) |
| Yanıtı belgede var | 36/80 (%45,0) | 69/80 (%86,2) |
| Yanıtı belgede yok | 18/20 (%90,0) | 20/20 (%100,0) |
| Aynı dil · bilgi var | 36/40 (%90,0) | 38/40 (%95,0) |
| Farklı dil · bilgi var | 0/40 (%0,0) | 31/40 (%77,5) |
| TR belge → TR soru | 25/27 (%92,6) | 27/27 (%100,0) |
| TR belge → EN soru | 7/27 (%25,9) | 25/27 (%92,6) |
| EN belge → TR soru | 3/23 (%13,0) | 16/23 (%69,6) |
| EN belge → EN soru | 19/23 (%82,6) | 21/23 (%91,3) |
| PDF | 31/52 (%59,6) | 49/52 (%94,2) |
| Fotoğraf | 23/48 (%47,9) | 40/48 (%83,3) |
| Metin PDF | 23/38 (%60,5) | 36/38 (%94,7) |
| Taranmış PDF | 8/14 (%57,1) | 13/14 (%92,9) |
| JPG | 11/24 (%45,8) | 22/24 (%91,7) |
| PNG | 12/24 (%50,0) | 18/24 (%75,0) |

İki koşuda da 54 soru başarılıydı. 35 soru başarısızlıktan başarıya, 0 soru başarıdan başarısızlığa geçti. 11 soru her iki koşuda da başarısız kaldı.

## Son sürümde sonuç türleri

- 69 × doğru yanıt
- 20 × doğru ret
- 10 × gereksiz ret
- 1 × yanlış değer

## Örnek yanıtlar

| Belge | Soru | Beklenen | Uygulamanın son yanıtı | Sonuç |
| --- | --- | --- | --- | --- |
| D250 (TR) | Sergi kaç gün sürecek? | Bilgi yok | Seçili belgelerde bu soruyu yanıtlamak için yeterli bilgi bulamadım. | Doğru ret |
| D250 (TR) | How many days will the exhibition last? | Bilgi yok | I couldn't find enough information in the selected documents to answer this question. | Doğru ret |
| D049 (TR) | İşçilik için kaç TL alındı? | 479 | 479 TL | Doğru yanıt |
| D049 (TR) | How much was charged for labour? | 479 | 479 TL | Doğru yanıt |
| D459 (EN) | Yedek parçalar kaç TL tuttu? | 196 | 196 TL | Doğru yanıt |
| D459 (EN) | What was the cost of spare parts? | 196 | 196 TL | Doğru yanıt |
| D021 (TR) | Who coordinates the event? | Erdem | I couldn't find enough information in the selected documents to answer this question. | Gereksiz ret |
| D196 (EN) | Kıyıda görülen ördek sayısı kaç? | 149 | Seçili belgelerde bu soruyu yanıtlamak için yeterli bilgi bulamadım. | Gereksiz ret |
| D332 (EN) | What was the price of the pencil case? | 190 | I couldn't find enough information in the selected documents to answer this question. | Gereksiz ret |
| D413 (EN) | Yolculuk kaç saat sürüyor? | Bilgi yok | Seçili belgelerde bu soruyu yanıtlamak için yeterli bilgi bulamadım. | Doğru ret |
| D413 (EN) | How many hours does the journey take? | Bilgi yok | I couldn't find enough information in the selected documents to answer this question. | Doğru ret |
| D176 (EN) | How many ducks were seen on the shore? | 128 | 428 ducks | Yanlış değer |

## Kapsam ve yorum

Seçim, recheck.py içinde sabit 710 tohumuyla yalnızca deney planı kullanılarak yapıldı. On kategorinin her birinden dört yanıtlı belge (Türkçe ve İngilizcede birer PDF ve birer fotoğraf benzetimi) ve bir yanıtsız belge alındı. Her birinde aynı alan iki dilde soruldu. Aynı dosya özetleri, sorular, beklenen değerler ve puanlama kuralları doğrulandı.

Doğru yanıt için hem yanıtta hem de sayfayla eşleşen alıntıda hedef değer arandı. Bilgi yoksa kaynaksız standart ret beklendi. Bu ölçüm tüm cümlelerin anlamını, yanıt dilini ve üslubu puanlamaz. Tam yanıtlar ve kaynaklar Izlek-Tekrar-100.csv dosyasında.

Geliştirme sırasında ilk koşudaki hatalar incelendi. Aynı şablonlar ve sözcükler yeni denemede de kullanıldı. Sonuçlar bu eşleştirilmiş alt küme için geçerlidir. Bağımsız bir genelleme tahmini veya teslim sürümünün 500 belge üzerindeki başarı oranı olarak yorumlanamaz. Yerel modelin çıktıları tekrarlarda değişebilir.
