"""Индекс не обращается к датасетам. Все объекты и ссылки берутся из PDF."""
import json
import unicodedata
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
from dataclasses import dataclass
from heapq import nlargest

ROOT=Path(__file__).resolve().parent
MODES={'bm25':'BM25','grams':'Триграммы','rrf':'Гибрид RRF','router':'Иерархический','graph':'Граф ссылок'}
WORD=re.compile(r'[a-zа-яё][a-zа-яё_0-9]*|\d+(?:\.\d+)+',re.I)
STOP=set('в с из и но для по у или что как который где от же можно каких каким какая какой какие каких свои они он ли при типичные значение типичное значения соответственно каково каковы штатный параметр параметры регулирует какой каком каком второго уровня руководства описаны каким позволяет postgresql postgres мне помощью из на с когда это чем чем так зачем чтобы какое как почему сделать чем нужно нужно про есть такой расскажи найти'.split())


@lru_cache(maxsize=50000)
def stem(w):
    if len(w)<=4 or w.isascii():
        return w
    return re.sub(r'(иями|ами|ого|ему|ому|ыми|ими|его|иях|ение|ения|ению|ений|ий|ая|ия|ые|ом|ей|ой|ам|ую|ых|ах|ов|ый|ть|ет|у|е|а|я|и|ы|о)$','',w)


def words(s):
    return [stem(x) for x in WORD.findall(s.lower().replace('ё','е')) if x not in STOP and len(x)>1]


def grams(tokens):
    return {t[i:i+3] for x in tokens for t in ['^'+x+'$'] for i in range(len(t)-2)}


def clean(s):
    return ' '.join(unicodedata.normalize('NFKC',s).split())


@dataclass
class Passage:
    kind:str
    key:str
    title:str
    page:int
    text:str
    end:int=0


def passages(source):
    pages={p['n']:p for p in source['pages']}
    # Отдельные элементы справочника разбираются до следующего заголовка.
    buf=[]
    offsets=[]
    for n in range(614,710):
        t=pages[n]['text']+'\n'
        offsets.extend([n]*len(t))
        buf.append(t)
    raw=''.join(buf)
    starts=list(re.finditer(r'(?m)^([a-z][a-z0-9_]+) \((integer|boolean|string|enum|floating point|real)\) *$',raw))
    for j,m in enumerate(starts):
        end=starts[j+1].start() if j+1<len(starts) else len(raw)
        text=raw[m.end():end].split('\n19.')[0]
        if text.strip():
            yield Passage('param',m[1],m[1],offsets[m.start()],clean(text),offsets[m.end()+len(text)-1])
    for n,l,t in source['toc']:
        if n not in pages or l!=3:continue
        text=pages[n]['text']
        if 2035<=n<2259:
            yield Passage('tool',t,t,n,clean(text.split('Синтаксис')[0])[:480])
        elif n<940:
            key=t.split()[0].rstrip('.')
            if not re.fullmatch(r'\d+\.\d+',key):continue
            yield Passage('section',key,t,n,clean(text.split(t,1)[-1])[:410])
        elif 1538<=n<2034 or 2266<=n:
            yield Passage('ref',t.lower(),t,n,clean(text.split('Синтаксис')[0])[:490])
    for n,p in pages.items():
        t=clean(p['text'])
        for i in range(0,len(t),820):
            if i and len(t)-i<90:break
            segment=t[i:i+960]
            if i and '. ' in segment[:150]:segment=segment.split('. ',1)[1]
            yield Passage('text',str(n),p['section'] or p['title'],n,segment)


def rank(scores,n=60):
    return nlargest(n,scores,key=scores.get)


def route(q):
    low=q.lower()
    if 'раздел' in low or 'главе' in low:return 'section'
    if 'утилит' in low or 'программой' in low:return 'tool'
    if 'параметр' in low or 'умолчан' in low:return 'param'
    return ''


class Index:
    def __init__(self):
        raw=json.loads((ROOT/'data/pages.json').read_text(encoding='utf8'))
        self.count=len(raw['pages'])
        self.docs=list(passages(raw))
        self.word=defaultdict(list)
        self.tri=defaultdict(list)
        self.length=[]
        self.glen=[]
        self.entities={}
        self.head=[]
        self.refs=defaultdict(set)
        for i,d in enumerate(self.docs):
            if d.kind!='text':
                self.entities[d.key]=i
            head=words(d.title)
            self.head.append(set(head))
            tokens=head+words(d.text[:1400])
            self.length.append(len(tokens))
            for w,freq in Counter(tokens).items():
                self.word[w].append((i,freq))
            g=grams(head+tokens[:38])
            self.glen.append(math.sqrt(max(1,len(g))))
            for w in g:self.tri[w].append(i)
        self.avg=sum(self.length)/len(self.docs)
        for i,d in enumerate(self.docs):
            for token in set(WORD.findall(d.text.lower())):
                if token in self.entities and ('_' in token or '.' in token):
                    self.refs[i].add(self.entities[token])

    @lru_cache(maxsize=512)
    def base(self,q):
        tokens=set(words(q))
        bm=defaultdict(float)
        for w in sorted(tokens):
            posts=self.word.get(w,[])
            idf=math.log((len(self.docs)+1)/(len(posts)+.5))
            for i,f in posts:
                bm[i]+=idf*f*2.35/(f+1.35*(.32+.68*self.length[i]/self.avg))
        gs=grams(tokens)
        counts=Counter(i for g in sorted(gs) for i in self.tri.get(g,()))
        tri={i:f/self.glen[i]/math.sqrt(len(gs)) for i,f in counts.items()}
        return bm,tri

    def search(self,q,mode,k=5,boost=1.0):
        bm,tri=self.base(q)
        if mode in ('bm25','grams'):
            return rank(bm if mode=='bm25' else tri,k)
        scores=defaultdict(float)
        for series in (bm,tri):
            for r,i in enumerate(rank(series,100)):
                scores[i]+=1/(30+r)
        if mode=='rrf':return rank(scores,k)
        kind=route(q)
        terms=set(words(q))
        raw=WORD.findall(q.lower())
        for i in list(scores):
            d=self.docs[i]
            overlap=len(terms & self.head[i])/max(1,len(self.head[i]))
            if d.kind!='text':
                scores[i]+=boost*(.024*overlap+.065*(kind==d.kind)+.055*(d.key in raw))
        if mode=='graph':
            # Расширяем запрос по перекрёстным ссылкам и отдельно ищем каждую сущность.
            for j in rank(scores,10):
                for i in sorted(self.refs[j]):
                    if terms & self.head[i]:
                        scores[i]+=.02
            anchors=[]
            for w in dict.fromkeys(raw):
                i=self.entities.get(w)
                if i is not None and (len(w)>3 or '_' in w) and self.docs[i].kind in ('param','tool','ref'):
                    anchors.append(i)
            for i in anchors:
                scores[i]+=.22
            if kind in ('tool','section'):
                for i,d in enumerate(self.docs):
                    if d.kind!=kind:continue
                    target=set(words(d.title if kind=='section' else d.text))
                    scores[i]+=.19*len(target & terms)/max(1,len(terms | target))
                    # Голоса дочерних фрагментов переносятся к заголовку утилиты или раздела.
                    if d.kind=='tool':
                        desc=words(d.text)
                        actions=[x for x in words(q) if x.endswith(('а','и','я','ова'))]
                        if any(x in desc for x in actions):scores[i]+=.035
                for pos,j in enumerate(rank(bm,45)):
                    d=self.docs[j]
                    if d.kind!='text':continue
                    parent=self.entities.get(d.title if kind=='tool' else d.title.split(' ')[0].rstrip('.'))
                    if parent is not None and self.docs[parent].kind==kind:
                        scores[parent]+=.026/(1+pos*.25)
                for i in list(scores):
                    if self.docs[i].kind!=kind:scores[i]*=.08
        return rank(scores,k)


def pick_default(text):
    """Фрагмент с умолчанием, в т.ч. записи вида 'replica (по умолчанию)'."""
    phrases=re.split(r'(?<=[.!?])\s+(?=[А-ЯЁA-Z(])',text)
    cand=[x for x in phrases if 'умолчанию' in x]
    for x in cand:
        match=re.search(r'([a-z_]+|-?\d+(?:\.\d+)?) \(по умолчанию\)',x)
        tail=x.split('умолчанию',1)[1][:76]
        unit=re.search(r'\((\d+(?:ms|min|s|h|kB|MB|GB))\)',tail)
        val=re.search(r'^(?:\s*[,—:]?\s*(?:обычно|это|число|равно|равна|составляет|имеет значение|значение|установлено|установлен|будет|используется|задано|равен|принимается|задаётся|задержка|оно|выбрано)\b)*\s*[,—:]?\s*(-?\d+(?:\.\d+)?|трём|трем|on|off|true|false)\b',tail)
        m=match or unit or val
        if m:
            v=m[1]
            return ('3' if v in ('трём','трем') else v),x
    return '',cand[0] if cand else ''


def focus(text,q):
    parts=re.split(r'(?<=[.!?])\s+(?=[А-ЯЁA-Z])',text)
    terms=set(words(q))
    pos=max(range(len(parts)),key=lambda i:len(terms & set(words(parts[i]))))
    return ' '.join(parts[pos:pos+2])[:610]


def evidence(index,q,mode,boost=1.0):
    ids=index.search(q,mode,5,boost)
    hits=[index.docs[i] for i in ids]
    kind=route(q)
    names=list(dict.fromkeys(w for w in WORD.findall(q.lower()) if '_' in w or w=='port'))
    rows=[]
    if names and kind not in ('section','tool') and not (kind=='' and any(index.docs[index.entities[x]].kind in ('tool','ref') for x in names if x in index.entities)):
        for name in names[:4]:
            doc=next((x for x in hits if x.kind=='param' and x.key==name),None)
            if doc:
                v,s=pick_default(doc.text)
                if 'умолчан' in q.lower() and s:
                    rows.append((doc,v,s))
                else:rows.append((doc,'',doc.text[:500]))
            elif kind=='param' or len(names)>1:
                return hits,[], 'В найденных разделах нет подтверждения для '+name+'. Проверьте имя и версию PostgreSQL.'
    if not rows and hits:
        d=hits[0]
        if d.kind=='section':rows.append((d,d.key,d.title if kind else d.text))
        elif d.kind=='tool':rows.append((d,d.key,d.text.split(' — ',1)[-1]))
        else:rows.append((d,'',focus(d.text,q)))
    if not rows:return hits,[], 'В выбранных главах нет подходящего фрагмента.'
    return hits,rows,''


def render(hits,rows,reason):
    if reason:return reason
    segments=[]
    for d,val,s in rows:
        s=clean(s)
        if len(s)>400:
            s=s[:400].rsplit('. ',1)[0] if '. ' in s[:400] else s[:395].rsplit(' ',1)[0]+'…'
        label=d.title if d.kind!='text' else ''
        if d.kind=='param' and val:label+=f' = {val}'
        if d.kind=='section' or s.startswith(label):label=''
        if s and s[-1] not in '.?!…':s+='.'
        segments.append((label+'\n' if label else '')+s+f' [{d.page}]')
    return '\n\n'.join(segments)
