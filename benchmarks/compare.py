"""Compare two independent HTTP runs for exactly the same 50 document pairs."""
import json
from collections import Counter
from pathlib import Path
from scoring import BASE, record_row
from publish import metric, sheet
from recheck import select


def compare():
    original, release = [], []
    for case in select():
        files = [BASE / source / (case['id']+'.json') for source in ('raw', 'release')]
        both = [json.loads(path.read_text(encoding='utf8')) for path in files]
        assert both[0]['sha256'] == both[1]['sha256']
        for record, sink in zip(both, (original, release)):
            assert record['case'] == case and set(record['answers']) == {'tr', 'en'}
            d = record_row(record)
            for a in d['answers']:
                sink.append((d, a))
    assert len(original) == len(release) == 100
    assert all((d['id'], a['question']) == (e['id'], b['question'])
               for (d, a), (e, b) in zip(original, release))

    outcomes = Counter((a['correct'], b['correct']) for (_, a), (_, b) in zip(original, release))
    lines = [
        '# İzlek · Aynı 50 belgede sürüm karşılaştırması', '',
        'Bu tabloda her iki sütun da aynı 100 soruyu kapsıyor. İlk sütun a3f03ce sürümünün 1.000 soruluk ölçümünden alındı. İkinci sütun teslim sürümünde yeni HTTP istekleriyle ölçüldü.',
        '',
        '| Küme | İlk sürüm | Teslim sürümü |',
        '| --- | ---: | ---: |'
    ]

    def group(label, test):
        def score(rows):
            return metric([(d, a) for d, a in rows if test(d, a)])
        lines.append(f'| {label} | {score(original)} | {score(release)} |')

    group('Tüm sorular', lambda d, a: True)
    group('Yanıtı belgede var', lambda d, a: d['expected'])
    group('Yanıtı belgede yok', lambda d, a: not d['expected'])
    for same in (True, False):
        label = 'Aynı dil' if same else 'Farklı dil'
        group(label+' · bilgi var', lambda d, a: d['expected'] and (d['language'] == a['qLang']) == same)
    for doc in ('TR','EN'):
        for q in ('TR','EN'):
            group(f'{doc} belge → {q} soru', lambda d, a: d['language'] == doc and a['qLang'] == q)
    for medium in ('PDF','Fotoğraf','Metin PDF','Taranmış PDF','JPG','PNG'):
        group(medium, lambda d, a: medium in (d['family'], d['kind']))

    lines += [
        '',
        f"İki koşuda da {outcomes[True,True]} soru başarılıydı. {outcomes[False,True]} soru başarısızlıktan başarıya, {outcomes[True,False]} soru başarıdan başarısızlığa geçti. {outcomes[False,False]} soru her iki koşuda da başarısız kaldı.",
        '',
        '## Son sürümde sonuç türleri', '',
    ]
    for label, n in Counter(a['outcome'] for d, a in release).most_common():
        lines.append(f'- {n} × {label.lower()}')
    lines += [
        '', '## Örnek yanıtlar', '',
        '| Belge | Soru | Beklenen | Uygulamanın son yanıtı | Sonuç |',
        '| --- | --- | --- | --- | --- |'
    ]
    seen = set()
    for d, a in release:
        key = (a['qLang'], d['language'], a['outcome'])
        if key in seen:
            continue
        seen.add(key)
        answer = a['answer'].replace('|', r'\|').replace('\n',' ')
        lines.append(f"| {d['id']} ({d['language']}) | {a['question']} | {d['expected'] or 'Bilgi yok'} | {answer} | {a['outcome']} |")
    lines += [
        '', '## Kapsam ve yorum', '',
        'Seçim, recheck.py içinde sabit 710 tohumuyla yalnızca deney planı kullanılarak yapıldı. On kategorinin her birinden dört yanıtlı belge (Türkçe ve İngilizcede birer PDF ve birer fotoğraf benzetimi) ve bir yanıtsız belge alındı. Her birinde aynı alan iki dilde soruldu. Aynı dosya özetleri, sorular, beklenen değerler ve puanlama kuralları doğrulandı.',
        '',
        'Doğru yanıt için hem yanıtta hem de sayfayla eşleşen alıntıda hedef değer arandı. Bilgi yoksa kaynaksız standart ret beklendi. Bu ölçüm tüm cümlelerin anlamını, yanıt dilini ve üslubu puanlamaz. Tam yanıtlar ve kaynaklar Izlek-Tekrar-100.csv dosyasında.',
        '',
        'Geliştirme sırasında ilk koşudaki hatalar incelendi. Aynı şablonlar ve sözcükler yeni denemede de kullanıldı. Sonuçlar bu eşleştirilmiş alt küme için geçerlidir. Bağımsız bir genelleme tahmini veya teslim sürümünün 500 belge üzerindeki başarı oranı olarak yorumlanamaz. Yerel modelin çıktıları tekrarlarda değişebilir.'
    ]
    return '\n'.join(lines)+'\n', sheet(release, 'release')


if __name__ == '__main__':
    summary, csv_text = compare()
    (BASE/'Izlek-Karsilastirma.md').write_bytes(summary.encode('utf8'))
    (BASE/'Izlek-Tekrar-100.csv').write_bytes(csv_text.encode('utf-8-sig'))
    print(summary)
