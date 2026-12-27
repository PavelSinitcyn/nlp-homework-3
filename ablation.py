"""Repeat the same RAG prompts without logit bias, reusing identical calls."""
import hashlib
import json
from local_llm import prompt, request, samples, serve
from stats import OUT, read, LABELS
from engine import MODES


def run(model):
    stem="neutral" if model=="smol" else "qwen_rag"
    data={q['id']:q for q in samples()}
    cache=OUT/(stem+'_calls.jsonl')
    memo={r['key']:r['letter'] for r in read('calls') if not r['logit_bias']} if model=='smol' else {}
    if cache.exists():
        memo.update({r['key']:r['letter'] for r in read(stem+'_calls')})
    results=[]
    with serve(model), cache.open('a', encoding='utf8') as f:
        for r in read('rag'):
            q=data[r['id']]
            text=prompt(q['question'],q['options'],r['context'])
            key=hashlib.sha256(json.dumps([text,[]],ensure_ascii=False).encode()).hexdigest()
            if key not in memo:
                out=request('completion',dict(prompt=text,temperature=0,grammar='root ::= [ABCD]',
                            n_predict=1,cache_prompt=True,seed=1712,logit_bias=[]))
                letter=out['content']
                assert letter in list('ABCD') and not out.get('truncated')
                print(json.dumps(dict(key=key,letter=letter)),file=f,flush=True)
                memo[key]=letter
                print(q['id'],len(memo),flush=True)
            results.append(dict(id=q['id'],mode=r['mode'],call=key,
                           prediction=q['options']['ABCD'.index(memo[key])]))
    (OUT/(stem+'.jsonl')).write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in results),encoding='utf8')
    for m in MODES:
        print(m,[sum(r['prediction']==data[r['id']]['answer'] for r in results
                     if r['mode']==m and r['id'].startswith(task+'-')) for task in LABELS])


if __name__=='__main__':
    for model in ("smol","qwen"):
        run(model)
