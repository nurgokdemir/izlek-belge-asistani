"""Extra local model replays, separate from the scored HTTP run. Requires the app on PYTHONPATH."""
from pathlib import Path
import json
from izlek.ollama import Ollama
from izlek.grounded import answer
from izlek.retrieval import build_index, retrieve
from izlek.store import Document

class Observer(Ollama):
    raw=None
    def generate(self,system,prompt,schema):
        self.raw=super().generate(system,prompt,schema)
        return self.raw

base=Path(__file__).resolve().parent
model=Observer()
reports=[]
for key,lang in [('D280','tr'),('D245','en'),('D382','tr'),('D210','en'),('D106','en'),('D024','tr')]:
    record=json.loads((base/'raw'/f'{key}.json').read_text(encoding="utf8"))
    d=record['case']
    pages=[record['page']]
    doc=Document(key,d['file'],bytes.fromhex(record['sha256']),(base/'docs'/d['file']).read_bytes(),pages,index=build_index(pages,model.embed))
    question=d[lang]
    chunks=retrieve(question,{key:doc},model.embed,history=[])
    model.raw=None
    checked=answer(model,question,chunks,[])
    output=dict(doc=key,language=lang,question=question,expected=d["expected"],raw_model=model.raw,
                verified=checked['answer'],supported=checked['supported'],
                first_run=record['answers'][lang]['response']['answer'])
    print(key,d["expected"],model.raw,checked['supported'],flush=True)
    reports.append(output)
    (base/'diagnostic.json').write_text(json.dumps(reports,ensure_ascii=False,indent=2),encoding="utf8")
