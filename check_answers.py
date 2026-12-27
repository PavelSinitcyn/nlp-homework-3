"""Replay the actual /api/ask path without answer options. Score only after inference."""
import json
import re
from app import app, ask, Ask
from engine import Index, MODES
from local_llm import samples
from stats import OUT

# Required concepts in the quoted Russian parameter definitions, fixed before scoring.
CONCEPTS={
    'enable_bitmapscan': ('битов','сканирован'), 'log_disconnections': ('завершен','сеанс'),
    'wal_compression': ('сжим|сжат','образ','страниц','wal'),
    'log_lock_waits': ('журнал','ожида','блокиров'),
    'enable_hashjoin': ('соединен','хеш'),
    'enable_seqscan': ('последовательн','сканирован'),
    'track_io_timing': ('времен','ввода','вывода'),
    'archive_mode': ('сегмент','wal','архив'),
}


def grade(q, result, sources):
    text=result['answer']
    task=q['id'].split('-')[0]
    if not q['refs']:
        return bool(result['refused'] and not result['used'] and 'нет подтверждения' in text)
    if result['refused']:
        return False
    expected=[(x['key'],x['page']) for x in sources]
    if [(x['key'],x['page']) for x in result['used']]!=expected:
        return False
    if [int(n) for n in re.findall(r'\[(\d+)\]',text)]!=[n for _,n in expected]:
        return False
    if task in ('facts','pairs'):
        headers=[block.splitlines()[0] for block in text.split('\n\n')]
        return headers==[k+' = '+v for k,v in zip(q['refs'],q['answer'].split(' / '))]
    if task=='search':
        return text.startswith(q['answer']+'. ')
    if task=='tools':
        return text.split()[0]==q['answer']
    key=q['refs'][0]
    return text.startswith(key+'\n') and all(re.search(pattern,text.lower().split('\n',1)[1])
                                              for pattern in CONCEPTS[key])


def run():
    app.state.index=Index()
    refs=json.loads((OUT/'sources.json').read_text())
    rows=[]
    for q in samples():
        for mode in MODES:
            result=ask(Ask(q=q['question'],mode=mode))[0]
            used=[dict(key=x['key'],page=x['page']) for x in result['sources'] if x['used']]
            row=dict(id=q['id'],mode=result['mode'],answer=result['answer'],
                     refused=result['refused'],used=used)
            row['passed']=grade(q,row,refs[q['id']])
            rows.append(row)
    (OUT/'answers.jsonl').write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),
                                     encoding='utf8')


if __name__=='__main__':
    run()
