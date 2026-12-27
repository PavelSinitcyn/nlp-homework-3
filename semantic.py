"""Dense retrieval + cross-encoder for the structured portion of the PG manual."""
import hashlib
import os
import json
import re
from functools import lru_cache

from engine import clean, ROOT, WORD, route, evidence, pick_default, words

MODEL=ROOT/'models'
CACHE=MODEL/'passages.npz'


@lru_cache(maxsize=1)
def introductions():
    return {p['n']:clean(p['text']).partition('Описание')[2][:305]
            for p in json.loads((ROOT/'data/pages.json').read_text())['pages']
            if 2035<=p['n']<=2258}


def synopsis(d):
    if d.kind=='section':return d.title
    if d.kind=='tool':return d.text.split(' — ',1)[-1]+'. '+introductions().get(d.page,'')
    return d.title+' '+d.text[:180]


class Encoder:
    def __init__(self,name):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        so=ort.SessionOptions()
        so.intra_op_num_threads=2
        so.inter_op_num_threads=1
        so.add_session_config_entry('session.intra_op.allow_spinning','0')
        self.session=ort.InferenceSession(str(MODEL/(name+'.onnx')),so,providers=['CPUExecutionProvider'])
        self.tokenizer=Tokenizer.from_file(str(MODEL/(name+'.json')))
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id('<pad>') or 0)
        self.cross=name=='cross'

    def __call__(self,items):
        import numpy as np
        batch=self.tokenizer.encode_batch(items)
        inputs={'input_ids':[x.ids for x in batch],'attention_mask':[x.attention_mask for x in batch],
                'token_type_ids':[x.type_ids for x in batch]}
        inp={v.name:np.array(inputs[v.name],dtype=np.int64) for v in self.session.get_inputs()}
        out=self.session.run(None,inp)[0]
        if self.cross:return out.reshape(-1)
        if out.ndim==3:
            mask=inp['attention_mask'][:,:,None]
            out=(out*mask).sum(axis=1)/mask.sum(axis=1)
        return (out/np.maximum(np.linalg.norm(out,axis=1,keepdims=True),1e-10)).astype('float32')


class Semantic:
    def __init__(self,ix):
        import numpy as np
        self.ix=ix
        self.docs=[d for d in ix.docs if d.kind!='text']
        self.encoder=Encoder('dense')
        texts=[synopsis(d) for d in self.docs]
        stamp=hashlib.sha256(('v1\n'+'\n'.join(texts)).encode()).hexdigest()
        self.vec=None
        if CACHE.exists():
            with np.load(CACHE,allow_pickle=False) as z:
                if str(z['stamp'])==stamp:self.vec=z['vec']
        if self.vec is None:
            rows=[self.encoder(texts[i:i+12]) for i in range(0,len(texts),12)]
            self.vec=np.vstack(rows)
            tmp=CACHE.with_suffix('.%d.tmp.npz'%os.getpid())
            np.savez(tmp,stamp=stamp,vec=self.vec)
            tmp.replace(CACHE)
        assert self.vec.shape==(len(texts),384)
        self.cross=Encoder('cross')

    @lru_cache(maxsize=256)
    def retrieve(self,q):
        kind=route(q)
        dense=self.vec@self.encoder([q])[0]
        pool=[i for i,d in enumerate(self.docs) if not kind or d.kind==kind]
        candidates=sorted(pool,key=lambda i:-dense[i])[:10]
        graph,rows,reason=evidence(self.ix,q,'graph',1.5)
        first=[d for d in graph if d.kind==kind] if kind else []
        docs=[self.docs[i] for i in candidates]
        for d in first[:3]:
            if d not in docs:docs.append(d)
        logits=self.cross([(q,synopsis(d)) for d in docs])
        assert len(logits)==len(docs)
        scores={}
        for i,d in enumerate(docs):
            g=1/(first.index(d)+1) if d in first else 0
            s=float(logits[i])+1.5/(i+1)
            if kind=='section':s+=8*g
            if kind=='tool':
                terms=set(words(q))
                # Prefer matching the action, not the name of a utility mentioned as input.
                verb=words(synopsis(d))[0]
                s+=2.5*(verb in terms)
            scores[d.key]=s
        docs.sort(key=lambda d:-scores[d.key])
        if kind=='param':
            names=list(dict.fromkeys(WORD.findall(q.lower())))
            exact=[self.ix.docs[self.ix.entities[w]] for w in names
                   if w in self.ix.entities and self.ix.docs[self.ix.entities[w]].kind=='param']
            if any('_' in w and w not in self.ix.entities for w in names):
                return docs[:5],[],'В справочнике нет подтверждения для указанного параметра.'
            if exact:
                found=[]
                for d in exact:
                    v,s=pick_default(d.text) if 'умолчан' in q.lower() else ('','')
                    found.append((d,v,s or d.text[:500]))
                return (exact+[d for d in docs if d not in exact])[:5],found,''
        if kind in ('section','tool'):
            d=docs[0]
            return docs[:5],[(d,d.key,d.text.split(' — ',1)[-1] if kind=='tool' else d.title)],''
        if not kind and rows and rows[0][0].kind!='text':
            return graph,rows,reason
        d=docs[0]
        return docs[:5],[(d,'',d.text[:500])],''


if __name__=='__main__':
    from engine import Index
    engine=Semantic(Index())
    print(engine.vec.shape,flush=True)
    print(engine.retrieve('Какая утилита создаёт резервную копию?')[1])
