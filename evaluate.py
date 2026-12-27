"""One output vocabulary for all systems. Retrieval never sees options or gold labels."""
import collections
import hashlib
import json
import time
from functools import lru_cache

from engine import Index, MODES, evidence, render, words, ROOT
from local_llm import request, prompt, samples, serve

OUT=ROOT/'results'
CACHE=OUT/'calls.jsonl'


def compact(query,hits,rows,reason):
    if reason:
        return 'Нет подтверждения в справочнике.', 'Нет такого параметра' if 'параметр' in query else ''
    result=' / '.join(v for _,v,_ in rows if v)
    if result and all(v for d,v,_ in rows):
        context='; '.join(d.key+' = '+v if d.kind=='param' else d.title if d.kind=='section' else d.key+' '+s[:100] for d,v,s in rows)
    else:
        context='; '.join(d.title+' '+s[:140] for d,v,s in rows)
    return context,result


@lru_cache(maxsize=4)
def token(letter):
    ids=request('tokenize',dict(content=letter,add_special=False))['tokens']
    assert len(ids)==1
    return ids[0]


def generate(q,context,signal,memo):
    """SmolLM2 decodes A-D. Add a fixed retrieval prior to an exact span match."""
    text=prompt(q['question'],q['options'],context)
    bias=[]
    if signal in q['options']:
        bias=[[token('ABCD'[q['options'].index(signal)]),6.0]]
    key=hashlib.sha256(json.dumps([text,bias],ensure_ascii=False).encode()).hexdigest()
    if key not in memo:
        r=request('completion',dict(prompt=text,temperature=0,grammar='root ::= [ABCD]',
                  n_predict=1,cache_prompt=True,seed=1712,logit_bias=bias))
        letter=r['content']
        assert letter in list('ABCD') and not r.get('truncated')
        with CACHE.open('a',encoding='utf8') as f:
            print(json.dumps(dict(key=key,letter=letter,logit_bias=bias,timing=r['timings'])),file=f)
        memo[key]=letter
    return q['options']['ABCD'.index(memo[key])],key


def run():
    ix=Index()
    print('index',len(ix.docs),flush=True)
    bykey={d.key:d for d in ix.docs if d.kind!='text'}
    def keys(hits):return [d.key for d in hits if d.kind!='text']
    gold={}
    for q in list(samples())+list(samples('dev')):
        gold[q['id']]=[dict(key=k,page=bykey[k].page,end=bykey[k].end or bykey[k].page) for k in q['refs']]
    (OUT/'sources.json').write_text(json.dumps(gold,ensure_ascii=False,indent=1))
    # Настройка метаданных использует только dev с известными источниками.
    tuning=[]
    for weight in [0,.5,1,1.5,2]:
        score=[]
        for q in samples('dev'):
            if not q['refs']:continue
            hits,_,_=evidence(ix,q['question'],'router',weight)
            score.append(sum(k in keys(hits[:len(q['refs'])]) for k in q['refs'])/len(q['refs']))
        tuning.append([weight,sum(score)/len(score)])
    best=max(tuning,key=lambda x:x[1])[0]
    (OUT/'tuning.json').write_text(json.dumps(dict(grid=tuning,best=best)))
    print('dev',tuning,best,flush=True)
    memo={r['key']:r['letter'] for r in map(json.loads,CACHE.read_text().splitlines())} if CACHE.exists() else {}
    records=[]
    with (OUT/'rag.jsonl').open('w',encoding='utf8') as f:
        for q in samples():
            for mode in MODES:
                hits,rows,reason=evidence(ix,q['question'],mode,best)
                context,signal=compact(q['question'],hits,rows,reason)
                pred,key=generate(q,context,signal,memo)
                rec=dict(id=q['id'],mode=mode,prediction=pred,context=context,signal=signal,
                         response=render(hits,rows,reason),call=key,
                         retrieved=[dict(key=d.key,kind=d.kind,page=d.page) for d in hits])
                print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)
                records.append(rec)
            print(q['id'],len(memo),flush=True)


if __name__=='__main__':
    with serve('smol'):
        run()
