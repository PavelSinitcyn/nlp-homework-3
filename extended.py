"""Re-run five text systems on both splits, and extend the no-context baselines."""
import json
from app import app, ask, Ask
from check_answers import grade
from engine import Index, MODES
from local_llm import serve, choose
from pro_eval import questions
from stats import OUT, read, LABELS

def baseline():
    for model in ('smol','qwen'):
        with serve(model,18986), (OUT/(model+'_holdout.jsonl')).open('w') as f:
            for q in questions():
                if q['split']!='holdout':continue
                value=choose(dict(question=q['question'], options=q['options']),port=18986)
                print(json.dumps(dict(id=q['id'],prediction=value),ensure_ascii=False),file=f,flush=True)
                print(model,q['id'],flush=True)


def extractive():
    ix=app.state.index=Index()
    with (OUT/'extended.jsonl').open('w') as f:
        for q in questions():
            refs=[dict(key=k,page=ix.docs[ix.entities[k]].page) for k in q['refs']]
            for mode in MODES:
                r=ask(Ask(q=q['question'],mode=mode))[0]
                used=[dict(key=d['key'],page=d['page']) for d in r['sources'] if d['used']]
                row=dict(id=q['id'],mode=mode,answer=r['answer'],used=used,refused=r['refused'])
                row['passed']=grade(q,row,refs)
                print(json.dumps(row,ensure_ascii=False),file=f)


def summary():
    qs=questions()
    raw=read('extended')
    table={}
    for mode in ['smol','qwen',*MODES]:
        if mode in MODES:
            decisions={x['id']:x['passed'] for x in raw if x['mode']==mode}
        else:
            pred={x['id']:x['prediction'] for x in read(mode)+read(mode+'_holdout')}
            decisions={q['id']:pred[q['id']]==q['answer'] for q in qs}
        assert len(decisions)==len(qs)
        table[mode]={}
        for split in ('test','holdout'):
            acc={k:sum(decisions[q['id']] for q in qs if q['split']==split and
                        q['id'].startswith(k+'-')) for k in LABELS}
            table[mode][split]=dict(acc=acc,total=sum(acc.values()))
    return table


if __name__=='__main__':
    baseline()
    extractive()
    (OUT/'extended.json').write_text(json.dumps(summary(),indent=2)+'\n')
