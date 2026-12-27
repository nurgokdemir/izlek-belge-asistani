"""Fixed release subset. Select only from the plan, never by inspecting prior results."""
import argparse,json,random
from collections import Counter
from pathlib import Path
from run import run_case
from scoring import BASE, PLAN, record_row, summarize

def select():
    rng=random.Random(710)
    rows=[]
    for category in range(10):
        group=[d for d in PLAN if d["subject"]==category]
        for lang in ("tr","en"):
            for family in (("pdf","scan"),("png","jpg")):
                items=[d for d in group if d["language"]==lang and d["kind"] in family and d["expected"]]
                rows.append(rng.choice(items))
        absent=[d for d in group if not d["expected"]]
        rows.append(rng.choice(absent))
    rng.shuffle(rows)
    assert len(rows)==len(set(r["id"] for r in rows))==50
    return rows

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--plan-only',action="store_true")
    opts=parser.parse_args()
    rows=select()
    ids=[d['id'] for d in rows]
    print('Preselected 50 pairs:',','.join(ids),flush=True)
    print(Counter((r['language'],r['kind']) for r in rows))
    if opts.plan_only:return
    out=BASE/'release'
    out.mkdir(exist_ok=True)
    hashes=json.loads((BASE/'hashes.json').read_text()) if (BASE/'hashes.json').exists() else {}
    for n,d in enumerate(rows,1):
        row=record_row(run_case(d,opts.port,hashes,out))
        print(n,d['id'],[a['outcome'] for a in row['answers']],flush=True)
    print('Complete.',flush=True)

if __name__=="__main__":main()
