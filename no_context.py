"""Control: same Qwen, question, decoder and candidate texts, empty evidence."""
import argparse
import json
from local_llm import serve
from pro_eval import questions, predict, report, OUT

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args()
    path=OUT/'control.jsonl'
    done=set()
    if args.resume and path.exists():
        done={r['id'] for r in map(json.loads,path.read_text().splitlines())}
    with path.open('a' if args.resume else 'w') as f,serve('instruct'):
        for q in questions():
            if q['id'] in done:continue
            result=predict(q['question'],q['options'],'')
            print(json.dumps(dict(id=q['id'],context='',**result),ensure_ascii=False),file=f,flush=True)
            print(q['id'],flush=True)
    scores=report(path)['splits']
    path.with_suffix('.json').write_text(json.dumps(scores,indent=2)+'\n')
    print(scores)
