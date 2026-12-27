import unittest
import json
from collections import Counter
from local_llm import samples
from engine import Index,ROOT,evidence,MODES
from dialogue import refine
from stats import score,read


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ix=Index()
        cls.pages={d.page for d in cls.ix.docs}
        cls.best=json.loads((ROOT/'results/tuning.json').read_text())['best']

    def test_corpus(self):
        self.assertGreater(self.ix.count,500)
        self.assertEqual(len(self.ix.docs),5461)
        self.assertTrue(all(1<=x.page<=3040 for x in self.ix.docs))

    def test_questions(self):
        items=list(samples())+list(samples('dev'))
        self.assertEqual(len({x['question'] for x in items}),80)
        for q in items:
            self.assertEqual(len(set(q['options'])),4)
            self.assertIn(q['answer'],q['options'])
            for k in q['refs']:self.assertIn(k,self.ix.entities)
            if not q['refs']:
                self.assertEqual(q['answer'],'Нет такого параметра')
                name=q['question'].split('параметр ')[1].split()[0]
                self.assertNotIn(name,self.ix.entities)

    def test_split(self):
        self.assertFalse(set(x['id'] for x in samples()) & set(x['id'] for x in samples('dev')))
        self.assertEqual(Counter(q['id'].split('-')[0] for q in samples()),
                         {k:12 for k in ('facts','tools','refusal','search','pairs')})

    def test_metrics_and_trace(self):
        report=score()
        self.assertEqual(len(report['details']),420)
        calls={x['key']:x for x in read('calls')}
        for rec in report['details']:
            if rec['system'] in MODES:
                r=rec['result']
                self.assertEqual(r['prediction'],rec['options']['ABCD'.index(calls[r['call']]['letter'])])
                self.assertLessEqual(len(r['retrieved']),5)
                if rec['refs']:
                    self.assertTrue(r['retrieved'])
                for hit in r['retrieved']:
                    self.assertIn(hit['page'],self.pages)

    def test_natural_questions(self):
        for q,term in [('Как работает EXPLAIN ANALYZE?', 'выполняет запрос'),
                       ('Когда полезен индекс GIN?', 'инвертированные индексы'),
                       ('Как проверить план запроса?', 'EXPLAIN')]:
            h,r,err=refine(q,self.ix,*evidence(self.ix,q,'graph',self.best))
            self.assertFalse(err)
            self.assertIn(term,r[0][2])

    def test_pair_and_refusal(self):
        _,rows,err=evidence(self.ix,'Какие значения по умолчанию у work_mem и maintenance_work_mem?', 'graph',self.best)
        self.assertEqual([x[1] for x in rows],['4MB','64MB'])
        _,rows,err=evidence(self.ix,'Что регулирует параметр nonexistent_cache_987?', 'graph',self.best)
        self.assertTrue(err)
        self.assertFalse(rows)

    def test_application_answers(self):
        import app
        from check_answers import grade
        app.app.state.index=self.ix
        refs=json.loads((ROOT/'results/sources.json').read_text())
        recorded={(r['mode'],r['id']):r for r in read('answers')}
        self.assertEqual(len(recorded),300)
        for q in samples():
            rows=[app.ask(app.Ask(q=q['question'],mode=m))[0] for m in MODES]
            self.assertEqual({r['mode'] for r in rows},set(MODES))
            for r in rows:
                row=recorded[r['mode'],q['id']]
                self.assertEqual(row['answer'],r['answer'])
                self.assertEqual(row['refused'],r['refused'])
                self.assertEqual(row['used'],[dict(key=d['key'],page=d['page'])
                                               for d in r['sources'] if d['used']])
                self.assertEqual(row['passed'],grade(q,row,refs[q['id']]))
                if row['passed'] and q['refs']:
                    self.assertFalse(grade(q,dict(row,used=[]),refs[q['id']]))
                    self.assertFalse(grade(q,dict(row,answer=''),refs[q['id']]))

    def test_neutral_prompts(self):
        for stem in ('neutral','qwen_rag'):
            with self.subTest(stem=stem):
                self.check_generation(stem)

    def check_generation(self,stem):
        import hashlib
        from local_llm import prompt
        qmap={q['id']:q for q in samples()}
        calls={x['key']:x['letter'] for x in read('calls') if not x['logit_bias']} if stem=='neutral' else {}
        calls.update({x['key']:x['letter'] for x in read(stem+'_calls')})
        rows={(x['mode'],x['id']):x for x in read(stem)}
        self.assertEqual(len(rows),300)
        for r in read('rag'):
            q=qmap[r['id']]
            text=prompt(q['question'],q['options'],r['context'])
            key=hashlib.sha256(json.dumps([text,[]],ensure_ascii=False).encode()).hexdigest()
            row=rows[r['mode'],r['id']]
            self.assertEqual(row['call'],key)
            self.assertEqual(row['prediction'],q['options']['ABCD'.index(calls[key])])

    def test_replay(self):
        from unittest.mock import patch
        import app
        app.app.state.index=self.ix
        item=next(samples())
        with patch.object(app,'serve'), patch.object(app,'info',return_value={'model':True}), \
                patch.object(app,'choose',return_value=item['options'][0]) as fn:
            for mode in ('graph','qwen'):
                result=app.replay(app.Replay(id=item['id'],mode=mode))
                self.assertEqual(set(fn.call_args.args[0]),{'question','options'})
                self.assertEqual(bool(result['context']),mode=='graph')
                self.assertEqual(result['correct'],item['options'][0]==item['answer'])

    def test_reference_consistency(self):
        from engine import pick_default
        refs=json.loads((ROOT/'results/sources.json').read_text())
        items=list(samples())+list(samples('dev'))
        self.assertEqual(len(items),80)
        self.assertEqual(set(refs),{x['id'] for x in items})
        for item in items:
            docs=[self.ix.docs[self.ix.entities[key]] for key in item['refs']]
            self.assertEqual(refs[item['id']],[dict(key=d.key,page=d.page,end=d.end or d.page) for d in docs])
            task=item['id'].split('-')[0]
            if task in ('facts','pairs'):
                self.assertEqual(item['answer'],' / '.join(pick_default(d.text)[0] for d in docs))
            elif task in ('search','tools'):
                self.assertEqual(item['answer'],docs[0].key)
                self.assertEqual(docs[0].kind,'section' if task=='search' else 'tool')

    def test_summary(self):
        report=score()
        report.pop('details')
        self.assertEqual(report,json.loads((ROOT/'results/summary.json').read_text()))
