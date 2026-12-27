"""Generate fixed, stratified cases and record the expected answers before querying."""
import random, json, hashlib
from pathlib import Path
from collections import Counter
from content import make
from render import render

BASE = Path(__file__).resolve().parent
SEED = 483057
def cases():
    rng = random.Random(SEED)
    rows = []
    for lang_id,lang in enumerate(["tr","en"]):
        docs = []
        for sub in range(10):
            for j in range(25):
                variant = 2*j + lang_id
                index = variant*10 + sub
                pair = sub*25 + j
                if pair % 2 == 0:
                    kind = "scan" if pair%10==8 else "pdf"
                else:
                    kind = ("jpg","png")[(pair//2 + lang_id) % 2]
                docs.append(dict(i=index,variant=variant,subject=sub,language=lang,kind=kind))
        for kind,count in dict(pdf=10,scan=2+lang_id,jpg=7-lang_id,png=6).items():
            group = [d for d in docs if d['kind']==kind]
            rng.shuffle(group)
            order = [None]*count + [j%4 for j in range(len(group)-count)]
            rng.shuffle(order)
            for d,fid in zip(group,order):
                data=make(d["i"],lang,d["subject"],d["variant"])
                question=data['missing'] if fid is None else data['facts'][fid]
                expected=None if fid is None else str(question['value'])
                if expected:
                    assert any(expected in str(line) for line in data['lines']), (data,question)
                rows.append({**d,"id":f"D{d['i']+1:03d}","category":data['category'],
                             "title":data["title"],"lines":data['lines'],
                             "field":question.get('field','Belgede yok'),"expected":expected,
                             "tr":question["tr"],"en":question["en"]})
    rng.shuffle(rows)
    for j,row in enumerate(rows):
        ext={'pdf':'pdf','scan':'pdf','jpg':'jpg','png':'png'}[row['kind']]
        row['file']=row['id']+'.'+ext
        row['first']="tr" if j%2==0 else "en"
    return rows

if __name__=="__main__":
    docs=BASE/'docs'
    docs.mkdir(exist_ok=True)
    rows=cases()
    assert len(rows)==len(set(d["id"] for d in rows))==len(set(tuple(d["lines"]) for d in rows))==500
    assert sum(d['expected'] is None for d in rows)==50
    print(Counter((d['kind'],d['language'],d['expected'] is None) for d in rows),flush=True)
    path=BASE/'plan.json'
    text=json.dumps(rows,ensure_ascii=False,indent=2)
    if path.exists() and path.read_text(encoding='utf-8')!=text:
        raise RuntimeError("Existing plan differs. Use an empty directory.")
    path.write_text(text, encoding='utf-8')
    digests={}
    for n,d in enumerate(rows,1):
        target = docs/d['file']
        tmp = docs/("temp"+target.suffix)
        if not target.exists():
            render(d,tmp,d['kind'],d['i'])
            tmp.replace(target)
        digests[target.name]=hashlib.sha256(target.read_bytes()).hexdigest()
        if n%50==0:print("rendered",n,flush=True)
    assert len(set(digests.values()))==500
    (BASE/'hashes.json').write_text(json.dumps(digests,indent=2),encoding='utf8')
