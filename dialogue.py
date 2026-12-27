"""Маршрутизация свободного диалога по вложенным заголовкам руководства."""
import re
import json
from functools import lru_cache

from engine import Passage, ROOT, clean, route

@lru_cache(maxsize=1)
def headings():
    raw=json.loads((ROOT/'data/pages.json').read_text(encoding='utf8'))
    pages={p['n']:p['text'] for p in raw['pages']}
    result={}
    for n,level,title in raw['toc']:
        if n not in pages or level!=4 or n>=940:continue
        label=re.sub(r'^[0-9.]+\s*','',title)
        if not re.fullmatch(r'[A-Za-z][A-Za-z -]{2,40}',label):continue
        before,sep,after=pages[n].partition(title)
        if sep:
            result[label.lower()]=Passage('heading',label,title,n,clean(re.split(r'\n\d+\.\d+\.',after)[0])[:1150])
    return result


def refine(q,ix,hits,rows,reason):
    # Не подменяем поиск параметра, номера раздела и инструмента.
    if route(q):return hits,rows,reason
    lower=q.lower()
    matches=[d for term,d in headings().items() if re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',lower)]
    if matches:
        chosen=sorted(matches,key=lambda d:-len(d.key))[:2]
        return chosen+hits,[(d,'',d.text) for d in chosen],''
    synonyms=[(r'план\w* (?:выполнения )?запрос','explain'),
              (r'синхронн\w* (подтвержден|фиксац)','synchronous_commit'),
              (r'автоочист|автовакуу','autovacuum'),
              (r'буфер\w* (разделяем|общ)|разделяем\w* буфер','shared_buffers')]
    if not rows or rows[0][0].kind=='text' or not re.search('[a-z]',lower):
        for pattern,key in synonyms:
            if re.search(pattern,lower) and key in ix.entities:
                d=ix.docs[ix.entities[key]]
                return [d]+hits,[(d,'',d.text)],''
    return hits,rows,reason
