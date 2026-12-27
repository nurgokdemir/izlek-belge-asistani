"""Replay a fixed 500-doc study via actual HTTP; no direct calls to model or answer code."""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from datetime import datetime, timezone
from http.client import HTTPConnection
from time import perf_counter,sleep
from urllib.parse import quote
import argparse,json,hashlib,threading

BASE=Path(__file__).resolve().parent
def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")

class Client:
    def __init__(self,port):
        self.port=port
        self.headers={"X-Izlek":"1"}
    def api(self,verb,path,body=None,**headers):
        c=HTTPConnection("127.0.0.1",self.port,timeout=230)
        try:
            c.request(verb,"/api/"+path,body,{**self.headers,**headers})
            r=c.getresponse()
            if r.getheader("Set-Cookie"):
                self.headers["Cookie"]=r.getheader("Set-Cookie").split(";")[0]
            b=r.read()
            result=json.loads(b) if b else {}
            if r.status>=400:
                return dict(error=result.get("error","HTTP request failed"),status=r.status)
            return result
        finally:
            c.close()

def run_case(d,port,hashes,outdir):
    f=BASE/'docs'/d['file']
    for n in range(180):
        if f.exists():break
        sleep(1)
    raw=f.read_bytes()
    digest=hashlib.sha256(raw).hexdigest()
    if hashes:assert hashes[d['file']]==digest
    file=outdir/(d["id"]+'.json')
    if file.is_file():
        record=json.loads(file.read_text(encoding="utf8"))
        assert record["sha256"]==digest and record["case"]==d
        if len(record["answers"])==2:return record
    c=Client(port)
    c.api("GET","documents")
    record=dict(case=d,sha256=digest,start=stamp(),answers={})
    def save():
        temp=file.with_suffix(".tmp")
        temp.write_text(json.dumps(record,indent=2,ensure_ascii=False),encoding="utf8")
        temp.replace(file)
    start=perf_counter()
    upload=c.api("POST","documents",raw,**{"X-Filename":quote(d["file"])})
    record.update(upload=upload,upload_ms=round((perf_counter()-start)*1000))
    if "document" not in upload:
        record["end"]=stamp()
        record["answers"]={l:dict(error="upload",response=upload) for l in ("tr","en")}
        save()
        return record
    key=upload["document"]["id"]
    try:
        record["page"]=c.api("GET","documents/"+key+"/pages/1")
        for lang in (d["first"],"tr" if d["first"]=="en" else "en"):
            ts=stamp()
            began=perf_counter()
            data=dict(document_id=key,question=d[lang],mode="document",history=[])
            answer=c.api("POST","ask",json.dumps(data),**{"Content-Type":"application/json"})
            record["answers"][lang]=dict(start=ts,ms=round((perf_counter()-began)*1000),response=answer)
            record["end"]=stamp()
            save()
    finally:
        c.api("DELETE","documents/"+key)
    return record

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument("--port",type=int,default=8765)
    parser.add_argument("--workers",type=int,default=2)
    args=parser.parse_args()
    rows=json.loads((BASE/'plan.json').read_text(encoding='utf8'))
    hashes=json.loads((BASE/'hashes.json').read_text()) if (BASE/'hashes.json').exists() else {}
    out=BASE/'raw'
    out.mkdir(exist_ok=True)
    model=Client(args.port).api("GET","model")
    assert model.get("ready") and model["model"]=="qwen2.5:1.5b",model
    print(stamp(),model,args.workers,flush=True)
    meta=out.parent/'run-info.json'
    if not meta.exists():
        meta.write_text(json.dumps(dict(model=model,started=stamp(),workers=args.workers,
            plan_sha256=hashlib.sha256((BASE/'plan.json').read_bytes()).hexdigest()),indent=2))
    assert json.loads(meta.read_text())['plan_sha256']==hashlib.sha256((BASE/'plan.json').read_bytes()).hexdigest()
    n_done=0
    with ThreadPoolExecutor(max_workers=args.workers) as ex:
        jobs={ex.submit(run_case,d,args.port,hashes,out):d["id"] for d in rows}
        for job in as_completed(jobs):
            try:
                result=job.result()
                n_done+=1
                if n_done<=3 or n_done%10==0:
                    print(stamp(),n_done,result['case']['id'],result['case']['kind'],
                          [a.get('ms') for a in result['answers'].values()],flush=True)
            except Exception as e:
                print(stamp(),"FAIL",jobs[job],str(e)[:200],flush=True)
    print(stamp(),"Completed:",n_done,flush=True)
