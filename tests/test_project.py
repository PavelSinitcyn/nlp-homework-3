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
