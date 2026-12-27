"""Fresh retrieval and local Qwen completion, with no answer-specific score adjustment."""
import argparse
import hashlib
import json

from engine import Index, ROOT, route, render
from local_llm import samples, serve, request, PORT
from stats import LABELS, OUT


def questions():
    return list(samples())+json.loads((ROOT/'holdout.json').read_text())


def context(q,hits,rows,reason):
    if reason:return 'В документации нет такого параметра.'
    parts=[]
    for d,value,s in rows:
        if d.kind=='param' and value:parts.append(f'{d.key} = {value}')
        elif d.kind=='section':parts.append(d.title)
        elif d.kind=='tool':parts.append(d.key+' — '+s[:125])
        else:parts.append(d.title+' — '+s[:195])
    return '\n'.join(parts)


def instruction(q):
    if route(q)=='section':return 'Только номер раздела.'
    if route(q)=='tool':return 'Только имя программы.'
    if 'умолчан' in q.lower():
        return 'Только значения в указанном порядке через /.' if ' и ' in q else 'Только значение с единицей, если она указана.'
    return 'Укажи назначение или сообщи, что параметра нет.'


def completion(q,options,ctx):
    # The grammar is a symmetric list of all four strings. The retrieved text
    # never determines the grammar. The answer key is not an input.
    assert len(set(options))==4
    grammar='root ::= '+' | '.join(json.dumps(x,ensure_ascii=False) for x in sorted(options))
    prompt=('<|im_start|>system\nТы эксперт PostgreSQL. Отвечай кратко по справке. '
            'Скопируй точные числа и имена. Не объясняй ответ.<|im_end|>\n'
            '<|im_start|>user\n'+q+'\nСправка: '+ctx+'\n'+instruction(q)+
            '<|im_end|>\n<|im_start|>assistant\n')
    if route(q)=='param' and 'умолчан' not in q.lower():
        variants='\n'.join('• '+x for x in options)
        prompt=('<|im_start|>system\nВыбери фразу, наиболее точно передающую смысл справки. '
                'Воспроизведи один вариант дословно.<|im_end|>\n'
                '<|im_start|>user\n'+q+'\nВарианты:\n'+variants+'\nСправка: '+ctx+
                '<|im_end|>\n<|im_start|>assistant\nПодходящая фраза: «')
    return dict(prompt=prompt,grammar=grammar,temperature=0,seed=1712,n_predict=64,
                cache_prompt=True,stop=['<|im_end|>'])


def predict(q,options,ctx,port=PORT):
    body=completion(q,options,ctx)
    out=request('completion',body,port)
    assert not out.get('truncated') and out['content'] in options,out
    return dict(prediction=out['content'],sha256=hashlib.sha256(
        json.dumps(body,sort_keys=True).encode()).hexdigest())


def fetch(engine,q):
    hits,rows,reason=engine.retrieve(q)
    return dict(context=context(q,hits,rows,reason),answer=render(hits,rows,reason),
                retrieved=[dict(key=d.key,page=d.page) for d in hits],
                used=[dict(key=d.key,page=d.page) for d,_,_ in rows],refused=bool(reason))


def run(items,path,resume=False):
    from semantic import Semantic
    engine=Semantic(Index())
    previous={}
    if resume and path.exists():
        previous={r['id']:r for r in map(json.loads,path.read_text().splitlines())}
    with path.open('a' if resume else 'w') as f,serve('instruct'):
        for item in items:
            if item['id'] in previous:continue
            q=item['question']
            row=fetch(engine,q)
            pred=predict(q,item['options'],row['context'])
            print(json.dumps(dict(id=item['id'],**row,**pred),ensure_ascii=False),file=f,flush=True)
            print(item['id'],flush=True)


def report(path=OUT/'pro.jsonl',items=None):
    if items is None:items=questions()
    raw=list(map(json.loads,path.read_text().splitlines()))
    rows={r['id']:r for r in raw}
    assert len(rows)==len(raw)==len(items)
    records=[]
    for q in items:
        r=rows[q['id']]
        assert r['prediction'] in q['options']
        records.append(dict(**q,result=r,correct=r['prediction']==q['answer']))
    splits={}
    for split in sorted(set(r['split'] for r in records)):
        subset=[r for r in records if r['split']==split]
        acc={k:sum(r['correct'] for r in subset if r['id'].startswith(k+'-')) for k in LABELS}
        splits[split]=dict(acc=acc,total=sum(acc.values()),size=len(subset))
    return dict(splits=splits,records=records)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--dev',action='store_true')
    parser.add_argument('--resume',action='store_true',help='Only resume the same code, weights and question files')
    parser.add_argument('--score-only',action='store_true')
    args=parser.parse_args()
    items=list(samples('dev')) if args.dev else questions()
    path=OUT/('dev_pro.jsonl' if args.dev else 'pro.jsonl')
    if not args.score_only:run(items,path,args.resume)
    summary=report(path,items)['splits']
    path.with_suffix('.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(summary)
