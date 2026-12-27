"""Metrics for test only. Gold keys are section IDs, utility or parameter names."""
import json
from collections import Counter
from statistics import mean

from engine import MODES,ROOT
from local_llm import samples

LABELS={'facts':'Факты','search':'Навигация','refusal':'Ложные предпосылки','tools':'Задачи DBA','pairs':'Сравнение'}
SYSTEMS={'smol':'SmolLM2 · 135M','qwen':'Qwen2.5 · 0.5B',**MODES}
OUT=ROOT/'results'


def read(stem):
    return [json.loads(s) for s in (OUT/(stem+'.jsonl')).read_text(encoding='utf8').splitlines()]


def score():
    data=list(samples())
    refs=json.loads((OUT/'sources.json').read_text())
    details=[]
    table={}
    rag=read('rag')
    for system in SYSTEMS:
        recs=[r for r in rag if r['mode']==system] if system in MODES else read(system)
        pred={r['id']:r for r in recs}
        assert len(recs)==len(data)==len(pred),system
        correct=Counter()
        mrr=[]
        hit=[]
        pair=[]
        false=0
        for q in data:
            task=q['id'].split('-')[0]
            r=pred[q['id']]
            assert r['prediction'] in q['options']
            ok=r['prediction']==q['answer']
            correct[task]+=int(ok)
            if task=='refusal' and not q['refs']:false+=int(not ok)
            if system in MODES:
                keys=[x['key'] if x['kind']!='text' else '' for x in r['retrieved']]
                if task=='search':
                    ranks=[i+1 for i,key in enumerate(keys) if key in q['refs']]
                    hit.append(int(bool(ranks)))
                    mrr.append(1/min(ranks) if ranks else 0)
                if task=='pairs':
                    pair.append(int(set(q['refs'])<=set(keys)))
            details.append(dict(**q,system=system,correct=ok,sources=refs[q['id']],result=r))
        table[system]=dict(acc={k:correct[k] for k in LABELS},total=sum(correct.values()),
            false=false,mrr=round(mean(mrr),4) if mrr else None,hit=sum(hit) if hit else None,
            both=sum(pair) if pair else None)
    extra={}
    entries={(d['system'],d['id']):d for d in details if d['system'] in MODES}
    for name in ('answers','neutral','qwen_rag'):
        if not (OUT/(name+'.jsonl')).exists():continue
        rows=read(name)
        assert len(rows)==len(entries) and {(r['mode'],r['id']) for r in rows}==set(entries)
        counts={m:Counter() for m in MODES}
        for row in rows:
            d=entries[row['mode'],row['id']]
            if name!='answers':
                assert row['prediction'] in d['options']
                row['passed']=row['prediction']==d['answer']
            d[name]=row
            counts[row['mode']][row['id'].split('-')[0]]+=int(row['passed'])
        extra[name]={m:dict(acc={k:c[k] for k in LABELS},total=sum(c.values()))
                     for m,c in counts.items()}
    return dict(extra=extra,systems=SYSTEMS,labels=LABELS,table=table,details=details,
                tuning=json.loads((OUT/'tuning.json').read_text()))


if __name__=='__main__':
    report=score()
    (OUT/'summary.json').write_text(json.dumps({k:v for k,v in report.items() if k!='details'},
                                   ensure_ascii=False,indent=2),encoding='utf8')
    for key,v in report['table'].items():print(key,v)
