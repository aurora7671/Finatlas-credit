"""Build local supervised examples from the 10.2 Risk/Wording snapshots."""
import json, re, hashlib, sys
from pathlib import Path
from collections import Counter
import pandas as pd

def digest(s):
    return hashlib.sha256(' '.join(s.split()).casefold().encode()).hexdigest()

terms = re.compile(r'\b(?:refinanc\w*|debt\w*|liquidity|borrow\w*|loans?|bonds?|repay\w*|default\w*|maturit\w*|covenants?|credit\s+(?:facilit\w*|rating\w*|line\w*|risk\w*)|revolv\w*\s+credit)\b', re.I)
fields = {'Risk': {'risk_level','risk_categories','risk_source','affected_object'},
          'Wording': {'rhetoric_type','anchor_words'}}
def build(folder, bench, output):
    deny = {digest(t) for t in pd.read_parquet(bench)['Text']}
    stats, alltexts, records, seen = {}, set(), [], set()
    for task in fields:
        file = folder / f'FinAtlas_{task}_SFT_10.2.parquet'
        frame = pd.read_parquet(file)
        count = Counter(total=len(frame))
        for index, row in frame.iterrows():
            kind = str(row['文本类型'])
            if kind not in ('News','Report'):
                continue
            count['eligible'] += 1
            prompt = row['prompt']
            text = (prompt.split('\nText:\n',1)[1].rsplit('\n\nTask objective:',1)[0]
                    if task=='Risk' else prompt.split('\nContent:',1)[1]).strip()
            if not terms.search(text):
                continue
            count['hits'] += 1
            key = digest(text)
            if key in deny:
                count['bench_overlap'] += 1
                continue
            try:
                answer = json.loads(row['output'].rsplit('<output>',1)[1].split('</output>')[0])
                if set(answer)!=fields[task]: raise ValueError('unexpected fields')
                if not isinstance(answer['risk_categories' if task=='Risk' else 'anchor_words'],list): raise ValueError('expected array')
            except (IndexError,ValueError,TypeError,AssertionError):
                count['invalid'] += 1
                continue
            if (task,key) in seen:
                count['duplicate'] += 1
                continue
            seen.add((task,key))
            alltexts.add(key)
            if task=='Risk' and set(answer['risk_categories']) & {'Credit Risk','Liquidity Risk'}: count['credit_or_liquidity'] += 1
            count[kind] += 1
            count['kept'] += 1
            instruction = ('Extract financial risk exposure. Return JSON with risk_level, risk_categories, risk_source and affected_object.'
                           if task=='Risk' else 'Identify the rhetoric of the main financial claim. Return JSON with rhetoric_type and anchor_words.')
            records.append(dict(task=task,row=int(index),type=kind,text_id=key,
                                instruction=instruction,input=text,output=answer))
        stats[task]=dict(count,sha256=hashlib.sha256(file.read_bytes()).hexdigest())
    stats.update(unique_texts=len(alltexts),tasks=len(records),bench_sha256=hashlib.sha256(bench.read_bytes()).hexdigest())
    output.mkdir(parents=True,exist_ok=True)
    for name, data in [('counts.json',json.dumps(stats,indent=2)),('local-only.jsonl',''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records))]:
        with (output/name).open('x',encoding='utf8') as f:
            f.write(data)
    print(json.dumps(stats,indent=2))

if __name__ == '__main__':
    if len(sys.argv)!=4:
        sys.exit('python build_credit.py SFT_DIRECTORY BENCH_PARQUET NEW_OUTPUT_DIRECTORY')
    build(*map(Path,sys.argv[1:]))
