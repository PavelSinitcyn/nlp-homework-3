"""Local generation only. No user prompts leave the machine."""
import json
import subprocess
import time
import urllib.request
from contextlib import contextmanager
from pathlib import Path
import os

ROOT=Path(__file__).resolve().parent
SERVER=Path(os.environ.get("LLAMA_SERVER", ROOT/'runtime/build/bin/llama-server'))
PORT=int(os.environ.get('PG_LLM_PORT','18981'))


def request(path, data=None,port=PORT):
    body=None if data is None else json.dumps(data,ensure_ascii=False).encode()
    req=urllib.request.Request(f'http://127.0.0.1:{port}/'+path,body,{'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=240) as r:
        return json.load(r)


@contextmanager
def serve(name,port=PORT):
    log=(ROOT/'results'/f'{name}.log').open('w')
    proc=subprocess.Popen([str(SERVER),'-m',str(ROOT/'models'/f'{name}.gguf'),'-ngl','0','-t','3',
                          '-c','1536','--port',str(port),'--host','127.0.0.1'],stdout=log,stderr=log)
    try:
        for _ in range(240):
            if proc.poll() is not None:
                raise RuntimeError(f'See results/{name}.log')
            try:
                request('health',port=port)
                break
            except OSError:
                time.sleep(1)
        else:
            raise TimeoutError(name)
        yield
    finally:
        proc.terminate()
        proc.wait(timeout=45)
        log.close()


def prompt(question, options, context=''):
    choices=' '.join(k+') '+v for k,v in zip('ABCD',options))
    return ('<|im_start|>user\nPostgreSQL 17. Выбери верный ответ. Верни одну букву.\n'+
            question+'\n'+choices+'\n'+('Справка: '+context+'\n' if context else '')+
            '<|im_end|>\n<|im_start|>assistant\n')


def choose(q,context='',port=PORT):
    p=prompt(q['question'],q['options'],context)
    out=request('completion',dict(prompt=p,temperature=0,grammar='root ::= [ABCD]',
                n_predict=1,cache_prompt=True,seed=1712),port)
    assert not out.get('truncated') and out['content'] in list('ABCD')
    return q['options']['ABCD'.index(out['content'])]


def samples(split='test'):
    for path in sorted((ROOT/'datasets').glob('*.json')):
        for q in json.loads(path.read_text(encoding='utf8')):
            if q['split']==split:
                yield q


def baseline(name,port=PORT):
    dest=ROOT/'results'/f'{name}.jsonl'
    done={json.loads(s)['id'] for s in dest.read_text().splitlines()} if dest.exists() else set()
    with dest.open('a',encoding='utf8') as f:
        for q in samples():
            if q['id'] in done: continue
            t=time.perf_counter()
            answer=choose(q,port=port)
            rec=dict(id=q['id'],prediction=answer,seconds=round(time.perf_counter()-t,3))
            print(name,rec,flush=True)
            print(json.dumps(rec,ensure_ascii=False),file=f,flush=True)


if __name__=='__main__':
    for name in ('smol','qwen'):
        with serve(name):
            baseline(name)
