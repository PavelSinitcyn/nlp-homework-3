"""Prepare the Russian PostgreSQL manual. Page numbers are 1-based PDF page numbers."""
import hashlib
import json
import re
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'
URL = 'https://repo.postgrespro.ru/doc/pgsql/17.12/ru/postgres-A4.pdf'


def extract():
    import pymupdf as pdf
    path = DATA / 'ru.pdf'
    DATA.mkdir(exist_ok=True)
    if not path.exists():
        subprocess.run(['curl', '-fsSL', '--retry', '3', URL, '-o', str(path)],check=True)
    book=pdf.open(path)
    assert len(book)==3040 and hashlib.sha256(path.read_bytes()).hexdigest()=='77e80cc90f61577264681fdc166df82b5a59fcf44a8f4a5fa2f8aa6e581d9f12'
    toc=[(n,l,t.replace('\xa0',' ')) for l,t,n in book.get_toc() if n>0]
    pages=[]
    for n in [*range(448,940),*range(1538,2259),*range(2266,2401)]:
        page=book[n-1]
        labels=[t for k,l,t in toc if k<=n and l==2]
        start=max((k for k,l,t in toc if k<=n and l==2),default=0)
        subs=[t for k,l,t in toc if start<=k<=n and l==3]
        text=page.get_text(clip=pdf.Rect(0,51,page.rect.width,page.rect.height-52))
        text=re.sub('[\xad\x02\ufffd]\\s*','',text)
        text=re.sub(r'([а-яё])-\n([а-яё])',r'\1\2',text)
        text=re.sub(r'\n\d{2,4}\s*$', '', text.strip())
        pages.append(dict(n=n,title=labels[-1] if labels else '',section=subs[-1] if subs else '',text=text))
        if n%100==0:print(n,flush=True)
    result={'pages':pages,'toc':toc,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    (DATA/'pages.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
    print(len(pages),result['sha256'])


if __name__=='__main__':
    extract()
