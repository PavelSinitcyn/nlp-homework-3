"""Paired comparison of the two new runs. No inference and no score corrections."""
import json
from pro_eval import OUT, report


def compare():
    rag=report()
    base=report(OUT/'control.jsonl')
    result={}
    for split in ('test','holdout'):
        by_id={r['id']:r for r in base['records'] if r['split']==split}
        items=[r for r in rag['records'] if r['split']==split]
        assert set(by_id)=={r['id'] for r in items}
        fixed=[]
        lost=[]
        wrong=[]
        for item in items:
            key=item['id']
            if item['correct'] and not by_id[key]['correct']:fixed.append(key)
            if not item['correct'] and by_id[key]['correct']:lost.append(key)
            if not item['correct']:wrong.append(key)
        result[split]=dict(baseline=base['splits'][split],atlas=rag['splits'][split],
                           fixed=fixed,lost=lost,errors=wrong)
    return result


if __name__=='__main__':
    data=compare()
    for split,row in data.items():
        print(split,row['baseline']['total'],'->',row['atlas']['total'],'/',row['atlas']['size'],
              'helped',len(row['fixed']),'hurt',len(row['lost']))
    (OUT/'paired.json').write_text(json.dumps(data,indent=2)+'\n')


def describe_changes():
    source=OUT/'initial_descriptions.jsonl'
    if not source.exists():return
    first={r['id']:r for r in map(json.loads,source.read_text().splitlines())}
    items=[x for x in report()['records'] if x['id'].startswith('refusal-')]
    assert set(first)=={x['id'] for x in items}
    out={}
    for split in ('test','holdout'):
        subset=[x for x in items if x['split']==split]
        assert all(first[x['id']]['context']==x['result']['context'] for x in subset)
        out[split]=dict(before=sum(first[x['id']]['prediction']==x['answer'] for x in subset),
                        after=sum(x['correct'] for x in subset))
    (OUT/'description_audit.json').write_text(json.dumps(out,indent=2)+'\n')


if __name__=='__main__':
    describe_changes()
