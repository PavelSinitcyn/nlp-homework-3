import hashlib
import json
import unittest
from collections import Counter
from unittest.mock import patch

from engine import ROOT
from extended import summary
from local_llm import samples
from pro_eval import questions, report, completion
from stats import OUT, read, LABELS


class NewBenchmark(unittest.TestCase):
    def test_holdout(self):
        old=list(samples())+list(samples('dev'))
        new=[q for q in questions() if q['split']=='holdout']
        self.assertEqual(len(new),20)
        self.assertEqual(Counter(q['id'].split('-')[0] for q in new),{k:4 for k in LABELS})
        self.assertEqual(len({q['question'] for q in old+new}),100)
        self.assertTrue({k for q in old for k in q['refs']}.isdisjoint({k for q in new for k in q['refs']}))
        for q in new:
            self.assertEqual(len(set(q['options'])),4)
            self.assertIn(q['answer'],q['options'])

    def test_equal_grammar(self):
        for q in questions():
            a=completion(q['question'],q['options'],'context')
            b=completion(q['question'],q['options'][::-1],'unrelated')
            self.assertNotIn('logit_bias',a)
            self.assertEqual(a['grammar'],b['grammar'])
            self.assertEqual(a['grammar'],'root ::= '+' | '.join(
                json.dumps(x,ensure_ascii=False) for x in sorted(q['options'])))
            self.assertEqual(a['temperature'],0)

    def test_recorded_generation(self):
        data=report()
        self.assertEqual(len(data['records']),80)
        self.assertEqual(data['splits'],json.loads((OUT/'pro.json').read_text()))
        for item in data['records']:
            r=item['result']
            body=completion(item['question'],item['options'],r['context'])
            self.assertEqual(hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),r['sha256'])
            self.assertIn(r['prediction'],item['options'])
            self.assertTrue(r['refused'] or r['used'])
            for ref in r['used']:
                self.assertIn(ref,r['retrieved'])

    def test_control(self):
        main=report()
        control=report(OUT/'control.jsonl')
        self.assertEqual(control['splits'],json.loads((OUT/'control.json').read_text()))
        for a,b in zip(main['records'],control['records']):
            self.assertEqual(a['id'],b['id'])
            self.assertEqual(b['result']['context'],'')
            body=completion(b['question'],b['options'],'')
            self.assertEqual(hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest(),b['result']['sha256'])
            self.assertEqual(body['grammar'],completion(a['question'],a['options'],a['result']['context'])['grammar'])

    def test_extended(self):
        self.assertEqual(summary(),json.loads((OUT/'extended.json').read_text()))
        self.assertEqual(len(read('extended')),400)
        for key in ('smol','qwen'):
            self.assertEqual(len(read(key+'_holdout')),20)

    def test_live_replay(self):
        import app
        item=questions()[-1]
        with patch.object(app,'has_pro',return_value=True), patch.object(app,'semantic_search',return_value=([],[],'Отказ')) as find, \
                patch.object(app,'serve'), patch('pro_eval.predict',return_value={'prediction':item['options'][0]}) as fn:
            result=app.replay(app.Replay(id=item['id'],mode='atlas'))
            find.assert_called_once_with(item['question'])
            self.assertEqual(fn.call_args.args[:2],(item['question'],item['options']))
            self.assertEqual(result['prediction'],item['options'][0])

    def test_description_revision(self):
        if not (OUT/'initial_descriptions.jsonl').exists():
            self.skipTest('Historical prompt comparison not part of a fresh run')
        before=read('initial_descriptions')
        after={x['id']:x for x in read('pro') if x['id'].startswith('refusal-')}
        self.assertEqual(len(before),16)
        self.assertEqual(set(after),{r['id'] for r in before})
        for r in before:
            self.assertEqual(r['context'],after[r['id']]['context'])
            self.assertNotEqual(r['sha256'],after[r['id']]['sha256'])
