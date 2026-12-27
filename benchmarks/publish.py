"""Package all actual local HTTP responses after checking complete coverage."""
import sys
from pathlib import Path
from datetime import timedelta,timezone
from zipfile import ZipFile,ZIP_DEFLATED
from scoring import *
from monitor import page

def pct(a,b):
    return ('%'+format(100*a/b,'.1f').replace('.',',')) if b else '—'
def result(c,n):
    return f"{c}/{n} ({pct(c,n)})"
def metric(pairs):
    return result(sum(a['correct'] for d,a in pairs),len(pairs))

def sheet(records, source='raw'):
    csv_file=io.StringIO(newline='')
    w=csv.writer(csv_file,delimiter=';')
    w.writerow(["Belge","Biçim","Kategori","Belge dili","Soru dili","Dil eşleşmesi","Alan","Soru",
                "Beklenen","Uygulama yanıtı","Sonuç","Başarı (1/0)","Hedef metinde","Hedef yanıtta","Hedef alıntıda",
                "Alıntı sayfayla aynı","Kaynak alıntısı","Metin yöntemi","Okunan metin","Özgün metin",
                "Yanıt ms","Yükleme ms","Qwen yanıtı alındı","Soru başlangıcı (UTC)","Dosya SHA-256"])
    def safe(x):
        if x is None:return ''
        if type(x)==bool:return 'Evet' if x else 'Hayır'
        if isinstance(x,str) and x.lstrip().startswith(('=','+','-','@')):return "'"+x
        return x
    for d,a in sorted(records,key=lambda row:(row[0]["id"],row[1]["qLang"])):
        r=json.loads((BASE/source/(d["id"]+'.json')).read_text(encoding='utf8'))
        w.writerow(list(map(safe,[d['name'],d['kind'],d['category'],d['language'],a['qLang'],
                   "Aynı" if d['language']==a["qLang"] else "Farklı",d['field'],a['question'],d['expected'] or 'Bilgi yok',
                   a['answer'],a['outcome'],int(a['correct']),d['extracted'],a['valueHit'] if d['expected'] else None,
                   a['cited'] if d['expected'] else None,a['exact'] if a['supported'] else None,a['quote'],
                   d['method'],d['actual'],d['wanted'],a['ms'],d['uploadMs'],a['model'],
                   r['answers'][a['qLang'].lower()].get('start',''),r['sha256']])))
    return csv_file.getvalue()

def summary(s,records):
    docs=s['docs']
    yes=[p for p in records if p[0]['expected']]
    no=[p for p in records if not p[0]['expected']]
    pair=Counter(sum(a['correct'] for a in d['answers']) for d in docs)
    err=Counter(a['outcome'] for d,a in records)
    misses=[p for p in yes if not p[1]['correct']]
    ret=[p for p in yes if p[1]['outcome']=='Gereksiz ret']
    times=sorted(a['ms'] for d,a in records if a['ms'] is not None)
    supported=[p for p in records if p[1]['supported']]
    tz=timezone(timedelta(hours=3))
    ftime=lambda v:datetime.fromisoformat(v).astimezone(tz).strftime('%d.%m.%Y %H:%M:%S')
    out=['# İzlek · 500 belge testinin sonuçları','',
         'Bu tam ölçüm a3f03ce sürümüne aittir. Teslim sürümünün sonuçları aynı deneyden seçilen 50 belge için ayrıca raporlanır.', '',
         f"**{metric(records)}** soru başarılı. Bilgisi bulunan sorularda kaynaklı doğru yanıt oranı **{metric(yes)}**, bilgi bulunmayan sorularda doğru ret oranı **{metric(no)}**.",
         '',f"İki soruda da başarılı {pair[2]} belge, bir soruda başarılı {pair[1]} belge ve iki soruda da başarısız {pair[0]} belge vardı.",
         '', '## Dil ve biçim kırılımı','',
         '| Küme | Toplam başarı | Bilgi var | Bilgi yok |',
         '|---|---:|---:|---:|']
    def group(label,ps):
        out.append(f"| {label} | {metric(ps)} | {metric([p for p in ps if p[0]['expected']])} | {metric([p for p in ps if not p[0]['expected']])} |")
    for lang in ('TR','EN'):
        for question in ('TR','EN'):
            group(f"{lang} belge → {question} soru",[(d,a) for d,a in records if d['language']==lang and a['qLang']==question])
    group("Aynı dil",[(d,a) for d,a in records if d['language']==a['qLang']])
    group("Farklı dil",[(d,a) for d,a in records if d['language']!=a['qLang']])
    for k in ('TR','EN'):
        group(k+' soru',[(d,a) for d,a in records if a['qLang']==k])
        group(k+' belge',[(d,a) for d,a in records if d['language']==k])
    for k in ('PDF','Fotoğraf',*KINDS.values()):
        group(k,[(d,a) for d,a in records if k in (d['family'],d['kind'])])
    for k in sorted(set(d['category'] for d in docs)):
        group(k,[(d,a) for d,a in records if k==d['category']])
    out+=['','## Başarısız sorular','',
        f"- Belgede yanıt varken {err['Gereksiz ret']} gereksiz ret. Bunların {sum(d['extracted'] is True for d,a in ret)} tanesinde aranan değer, uygulamanın çıkardığı metinde mevcuttu.",
        f"- {err['Yanlış değer']} yanlış değer, {err['Kaynak yetersiz']} yetersiz kaynak, {err['Dayanaksız yanıt']} bilgi yokken verilen yanıt ve {err['Teknik hata']} teknik hata.",
        f"- {len(misses)} başarısız olumlu sorunun {sum(d['extracted'] is False for d,a in misses)} tanesinde beklenen değer okunan metinde bulunamadı. Bu sayım tek başına nedenselliği kanıtlamaz.",
        f"- Kaynak sunulan {len(supported)} yanıttan {sum(a['exact'] for d,a in supported)} tanesinde bütün alıntılar ilgili sayfanın çıkarılan metninde birebir mevcuttu. OCR'ın yanlış okuduğu bir alıntı da birebir eşleşebilir.",'',
        '## Dosya okuma','',
        '| Biçim | Okunabilir metin | Beklenen değer bulundu | Karakter hata oranı |',
        '|---|---:|---:|---:|']
    for k in [*KINDS.values(),'OCR toplamı','Tümü']:
        selected=[d for d in docs if k=='Tümü' or d['kind']==k or k=='OCR toplamı' and d['kind']!='Metin PDF']
        if not selected:continue
        present=[d for d in selected if d['expected']]
        out.append(f"| {k} | {result(sum(d['loaded'] for d in selected),len(selected))} | {result(sum(d['extracted'] for d in present),len(present))} | {pct(sum(d['edits'] for d in selected),sum(d['length'] for d in selected))} |")
    out+=['','Metin okuma, dosyadan boş olmayan bir sayfa metni çıkarılmasıdır. Karakter hata oranı, boşluklar sadeleştirildikten sonra Levenshtein düzenleme uzaklıkları toplamının özgün karakter sayısına oranıdır. Düşük değer daha iyidir.',
          '','## Koşul ve ölçütler','',
          f"- Türkiye saatiyle {ftime(s['started'])} – {ftime(s['end'])}. Süre {timedelta(seconds=round(s['elapsed']))}.",
          f"- Yerel sunucuya iki paralel işçiyle HTTP istekleri gönderildi. Her belge ayrı oturumda tek başına yüklendi, iki soru boş geçmişle soruldu ve belge kaldırıldı. Ortanca soru süresi {median(times)/1000:.2f} sn, yüzde 95 dilimi {times[math.ceil(.95*len(times))-1]/1000:.2f} sn. Yükleme bu sürelere dahil değildir.",
          f"- İzlek a3f03ce, Yalnız belge modu, Tesseract tur+eng, PDFium, nomic-embed-text ve qwen2.5:1.5b. {sum(a['model'] for d,a in records)} istekte yerel model etiketli geçerli uygulama yanıtı alındı. Web araması ve genel bilgi modu ölçülmedi.",
          "- 10 şablonun her birinden 50 tek sayfalık sentetik belge. 200 metin PDF, 50 görüntülü PDF, 125 JPG ve 125 PNG. Fotoğraf benzetimlerinde açı, gölge, netlik ve aydınlatma değişti. Gerçek kamerayla çekilen bağımsız örnekler değiller.",
          "- Her dilde 50 soru kalıbı vardır. Aynı bilgiye yönelik iki dildeki sorular eşleştirilmiştir. TR ve EN belgeleri bağımsız sentetik kayıtlardır. Bulgular bu küme ile sınırlıdır.",
          "- Sorular ve beklenen değerler ilk istekten önce kaydedildi. Her belgede tek hedef kullanıldı. Olumlu soruda uygulamanın destekli yanıtı beklenen değeri içermeli ve değer, aynı dosya ve sayfadan doğrulanan alıntıda da yer almalı. Harf büyüklüğü, aksanlar, yaygın tarih ve saat gösterimleri ile kod ayraçları normalleştirildi. Cümlelerin tamamının doğruluğu, yanıt dili veya çeviri kalitesi ayrıca puanlanmadı.",
          "- Olumsuz soruda uygulamanın bilgi yetersizliği mesajı vermesi, supported=false ve sources=[] döndürmesi gerekir. Servis hataları doğru ret sayılmaz.",
          "- Bu çalışma tek belgede hedef bilgi bulmayı ölçer. Çoklu belge karşılaştırması, uzun metin özeti, el yazısı, tam tablo yorumlama, internet araştırması ve 500 eşzamanlı kullanıcı kapsam dışıdır.",'']
    if (BASE/'diagnostic.json').is_file():
        audit=json.loads((BASE/'diagnostic.json').read_text(encoding='utf8'))
        out+=['## Ek inceleme · Altı ret örneği','',
              'Ana ölçümde reddedilen altı soru, çıkarılan metin ve aynı yerel modelle ayrıca çalıştırıldı. Aşağıdaki ham metinler bu ikinci denemeye aittir. Orijinal HTTP yanıtında modelin ara çıktısı saklanmaz. Seçilen örnekler 1.000 soruluk puana tekrar eklenmedi.', '',
              '| Belge | Soru | Hedef | Qwen’in ikinci denemedeki ham yanıtı | Uygulama |',
              '|---|---|---|---|---|']
        for x in audit:
            out.append(f"| {x['doc']} | {x['question']} | {x['expected']} | {x['raw_model']['answer']} | {'Yanıt' if x['supported'] else 'Ret'} |")
        out+=['','Bu denemelerin her birinde beklenen değer ham yanıtta vardı. D024 örneği çıkış şehrini de içeriyordu. Denetim katmanı altı yanıtı da eledi. İzlek’te grounded.py içindeki _align işlevi çoğu soru için soru ile kaynak satırı arasında sözcük benzerliği arıyor. Örneğin “Serginin küratörü kim?” ile “Curator Özge” aynı kelimeleri içermiyor. Bu denetim farklı dillerde veya eş anlamlı ifadelerde doğru değerin elenmesine yol açabiliyor. Bu altı seçili örnek bütün retlerin sebebini göstermez.','']
    return '\n'.join(out)

def publish(destination):
    s=state()
    assert s['complete'], 'Run unfinished'
    byid={d['id']:d for d in PLAN}
    hashes=json.loads((BASE/'hashes.json').read_text(encoding="utf8"))
    info=json.loads((BASE/'run-info.json').read_text(encoding="utf8"))
    assert info["plan_sha256"]==hashlib.sha256((BASE/'plan.json').read_bytes()).hexdigest()
    assert len(s["docs"])==len(hashes)==len(set(hashes.values()))==len(byid)==500
    for d in s['docs']:
        record=json.loads((BASE/'raw'/(d['id']+'.json')).read_text(encoding="utf8"))
        assert record['case']==byid[d['id']] and set(record['answers'])=={'tr','en'}
        assert record['sha256']==hashes[d['name']]==hashlib.sha256((BASE/'docs'/d['name']).read_bytes()).hexdigest()
    rows=[(d,a) for d in s["docs"] for a in d["answers"]]
    assert len(rows)==1000 and sum(d['expected'] is None for d,a in rows)==100
    files={'Izlek-500-Belge.html':page(s),'Izlek-Test-Sonucu.md':summary(s,rows),'Izlek-1000-Soru.csv':sheet(rows)}
    if (BASE/'release').is_dir():
        from compare import compare
        files['Izlek-Karsilastirma.md'],files['Izlek-Tekrar-100.csv']=compare()
        subset=[record_row(json.loads(p.read_text(encoding="utf8"))) for p in sorted((BASE/'release').glob('D*.json'))]
        first=min(r['start'] for r in subset)
        last=max(r['end'] for r in subset)
        sample=dict(docs=subset,started=first,end=last,complete=True,
                    elapsed=(datetime.fromisoformat(last)-datetime.fromisoformat(first)).total_seconds())
        files['Izlek-500-Belge.html']=page(dict(s,release=sample))
    destination.mkdir(exist_ok=True,parents=True)
    for name,text in files.items():
        (destination/name).write_bytes(text.encode("utf-8-sig" if name.endswith(".csv") else "utf8"))
    name='Izlek-Test-500.zip'
    with ZipFile(destination/name,'w',ZIP_DEFLATED,compresslevel=4) as z:
        for file in files:z.write(destination/file,'Izlek-500/'+file)
        for file in ['run-info.json','hashes.json','plan.json','content.py','render.py','prepare.py','run.py','scoring.py','report.html','monitor.py','publish.py','README.md']:
            z.write(BASE/file,'Izlek-500/'+file)
        for extra in ['diagnostic.py','diagnostic.json','recheck.py','compare.py']:
            if (BASE/extra).is_file():z.write(BASE/extra,'Izlek-500/'+extra)
        for record in sorted((BASE/'release').glob('D*.json')):
            z.write(record,'Izlek-500/release/'+record.name)
        for d in s['docs']:
            z.write(BASE/'docs'/d['name'],'Izlek-500/docs/'+d['name'])
            z.write(BASE/'raw'/(d['id']+'.json'),'Izlek-500/raw/'+d['id']+'.json')
    with ZipFile(destination/name) as z:
        assert z.testzip() is None
        assert sum('/docs/' in f for f in z.namelist())==500
        assert sum('/raw/' in f for f in z.namelist())==500
        if 'Izlek-Karsilastirma.md' in files:
            assert sum('/release/' in f for f in z.namelist())==50
    summarize(s)

if __name__=='__main__':
    publish(Path(sys.argv[1]) if len(sys.argv)>1 else BASE/'report')
