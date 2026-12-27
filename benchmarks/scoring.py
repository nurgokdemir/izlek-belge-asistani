"""Fixed evaluation rules. Inspectable from the raw HTTP results without Ollama."""
from pathlib import Path
from datetime import datetime
from functools import lru_cache
from collections import Counter
from statistics import median
import csv, hashlib, io, json, math, re, unicodedata

BASE=Path(__file__).resolve().parent
PLAN=json.loads((BASE/"plan.json").read_text(encoding="utf8"))
KINDS={"pdf":"Metin PDF","scan":"Taranmış PDF","jpg":"JPG","png":"PNG"}
PASS=("Doğru yanıt","Doğru ret")
REFUSALS={"I couldn't find enough information in the selected documents to answer this question.",
          "Seçili belgelerde bu soruyu yanıtlamak için yeterli bilgi bulamadım."}
def norm(s):
    t=unicodedata.normalize("NFKD",str(s).casefold().replace("ı","i"))
    return " ".join("".join(c for c in t if not unicodedata.combining(c)).split())
def clean(s):
    return " ".join(unicodedata.normalize("NFC",s).split())

@lru_cache(maxsize=2000)
def editdistance(a,b):
    if a==b:return 0
    prev=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        col=[i]
        for j,y in enumerate(b,1):
            col.append(min(prev[j]+1,col[-1]+1,prev[j-1]+int(x!=y)))
        prev=col
    return prev[-1]

MONTHS=("ocak|january|jan","subat|february|feb","mart|march|mar","nisan|april|apr","mayis|may",
        "haziran|june|jun","temmuz|july|jul","agustos|august|aug","eylul|september|sept|sep",
        "ekim|october|oct","kasim|november|nov","aralik|december|dec")
def match(v,s):
    """Match an entire value, never part of an identifier or decimal."""
    if v is None:return False
    t=norm(s)
    if re.fullmatch(r"[A-Z]{2}-\d{4}",v):
        pat=norm(v[:2])+r"\s*[-–—]?\s*"+v[3:]
    elif re.fullmatch(r"\d\d\.\d\d\.\d{4}",v):
        d,m,y=map(int,v.split("."))
        month=MONTHS[m-1]
        pat=rf"(?:0?{d}[-./]0?{m}[-./]{y}|{y}[-./]0?{m}[-./]0?{d}|0?{d} (?:{month}) {y}|(?:{month}) 0?{d}(?:st|nd|rd|th)?,? {y})"
    elif re.fullmatch(r"\d\d:\d\d",v):
        h,m=map(int,v.split(":"))
        clock=re.search(r"(?<!\d)(\d{1,2})[:.](\d\d)\s*([ap])\.?m\.?(?!\w)",t)
        if clock:
            return (int(clock[1])%12+12*(clock[3]=="p"),int(clock[2]))==(h,m)
        pat=rf"0?{h}[:.]{m:02}"
    elif v.isnumeric():
        return bool(re.search(r"(?<!\d)(?<!\d[.,:/-])"+v+r"(?!\d|[.,:/-]\d)",t))
    else:
        pat=re.escape(norm(v))
    return bool(re.search(r"(?<!\w)"+pat+r"(?!\w)",t))

def source_status(d,record,r):
    src=r.get("sources",[])
    pg=record.get("page",{}).get("text","")
    key=record.get("upload",{}).get("document",{}).get("id")
    quotes=[s.get("quote","") for s in src]
    exact=bool(key and src) and all(
        s.get("page")==1 and s.get("document_id")==key and s.get("name")==d["file"]
        and s.get("quote") and s["quote"] in pg for s in src)
    return exact,any(match(d["expected"],q) for q in quotes),"\n".join(quotes)

def response_row(record,lang):
    d=record["case"]
    raw=record["answers"][lang]
    r=raw["response"]
    question=d[lang]
    answer=r.get("answer","")
    positive=d["expected"] is not None
    model_ok=(r.get("engine")=="ollama" and r.get("model")=="qwen2.5:1.5b" and
              r.get("mode")=="document" and bool(answer) and type(r.get("supported"))==bool)
    supported=r.get("supported") is True
    exact,cited,quotes=source_status(d,record,r)
    good=match(d["expected"],answer)
    if not model_ok:
        outcome="Teknik hata"
    elif not positive:
        outcome="Doğru ret" if not supported and r.get("sources")==[] and answer in REFUSALS else "Dayanaksız yanıt"
    elif not supported:
        outcome="Gereksiz ret"
    elif not good:
        outcome="Yanlış değer"
    elif not (exact and cited):
        outcome="Kaynak yetersiz"
    else:
        outcome="Doğru yanıt"
    return dict(doc=d['id'],qLang=lang.upper(),question=question,
                answer=answer or r.get("error",""),ms=raw.get("ms"),engineMs=r.get("elapsed_ms"),
                model=model_ok,supported=supported,exact=exact,cited=cited,valueHit=good,
                quote=quotes,outcome=outcome,correct=outcome in PASS)

def record_row(record):
    d=record["case"]
    actual=record.get("page",{}).get("text","")
    wanted='\n'.join([d['title'],*d['lines']])
    loaded=bool(record.get('upload',{}).get('document') and actual)
    rows=[response_row(record,l) for l in ('tr','en') if l in record["answers"]]
    return dict(id=d['id'],name=d['file'],category=d['category'],language=d['language'].upper(),
        family="PDF" if d['kind'] in ('pdf','scan') else "Fotoğraf",kind=KINDS[d['kind']],
        field=d['field'],expected=d['expected'],loaded=loaded,uploadMs=record['upload_ms'],
        method=record.get('page',{}).get('method',''),actual=actual,wanted=wanted,
        edits=editdistance(clean(wanted),clean(actual)),length=len(clean(wanted)),
        extracted=match(d['expected'],actual) if d['expected'] else None,
        start=record["start"],end=record["end"],answers=rows)
cache={}
def state():
    found={}
    for p in (BASE/'raw').glob('D*.json'):
        st=p.stat()
        key=(st.st_mtime_ns,st.st_size)
        if p.stem not in cache or cache[p.stem][0]!=key:
            rec=json.loads(p.read_text(encoding="utf8"))
            assert rec['case']['id']==p.stem
            cache[p.stem]=key,record_row(rec)
        found[p.stem]=cache[p.stem][1]
    docs=[found[d['id']] for d in PLAN if d['id'] in found]
    info=json.loads((BASE/'run-info.json').read_text())
    end=max((d['end'] for d in docs),default=info['started'])
    duration=(datetime.fromisoformat(end)-datetime.fromisoformat(info['started'])).total_seconds()
    return dict(docs=docs,started=info['started'],end=end,elapsed=duration,
                complete=sum(len(d['answers'])==2 for d in docs)==500)

def summarize(state):
    docs=state['docs']
    pairs=[(d,a) for d in docs for a in d["answers"]]
    def stat(p):
        return (sum(a["correct"] for d,a in p),len(p))
    def show(p):
        c,n=stat(p)
        return f"{c}/{n} ({100*c/n:.1f}%)" if n else "—"
    print(state["end"], "completed",sum(len(d['answers'])==2 for d in docs), "elapsed",round(state["elapsed"]), "s")
    print('All',show(pairs),'known',show([p for p in pairs if p[0]["expected"]]),'missing',show([p for p in pairs if not p[0]["expected"]]))
    print(Counter(a["outcome"] for d,a in pairs))
    for name in ('family','kind','language','qLang','category'):
        def group(d,a):return a[name] if name=="qLang" else d[name]
        print(name, {v:show([(d,a) for d,a in pairs if group(d,a)==v]) for v in sorted(set(group(d,a) for d,a in pairs))})
    print("by language",[(doc,q,show([(d,a) for d,a in pairs if d['language']==doc and a['qLang']==q])) for doc in ['TR','EN'] for q in ['TR','EN']])
    if pairs:
        lat=sorted(a['ms'] for _,a in pairs if a["ms"])
        print('elapsed ms p50/p95',median(lat),lat[math.ceil(.95*len(lat))-1])
    print("both",Counter(sum(a['correct'] for a in d['answers']) for d in docs if len(d['answers'])==2))
    print("extraction",Counter((d['method'],d['extracted']) for d in docs))
    print("evidence",Counter((a['supported'],a['exact'],a['cited']) for d,a in pairs))
    print("model and uploads",sum(a['model'] for d,a in pairs),sum(d['loaded'] for d in docs))
    for k in KINDS.values():
        selected=[d for d in docs if d["kind"]==k]
        if selected:
            print(k,'CER',round(100*sum(d['edits'] for d in selected)/sum(d['length'] for d in selected),3))
if __name__=="__main__":
    summarize(state())
