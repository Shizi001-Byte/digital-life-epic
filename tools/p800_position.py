# 800 补：pure 池在原始题本上的位置分布 + 原始全体题材占比对照
import json, re, sys
sys.path.insert(0, '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning')
from q508_fill2 import rows, steps

MUL = re.compile(r'(?<=[\d)])\s*[xX]\s*\$?(?=(?:\d|\.\d|\())')
LET = re.compile(r"(?<![a-z])let\s+[A-Za-z](?![a-z])|if we let|substituting")
VAR = re.compile(r'\b\d+[a-zA-Z]\b(?!\w)|\b[a-zA-Z]\s*[+\-*/]\s*[\d(]')

def alg(r):
    h = 0
    for ln in steps(r['answer']):
        s = MUL.sub('*', ln)
        if re.search(r'(?<![a-z])[xX](?![a-z])', s) or LET.search(ln.lower()) or VAR.search(s):
            h += 1
    return h

idx = [i for i, r in enumerate(rows) if 4 <= len(steps(r['answer'])) <= 6 and alg(r) == 0]
N = len(rows)

def bucket(i):
    if i < 100: return '0_99'
    if i < 300: return '100_299'
    if i < 600: return '300_599'
    if i < 900: return '600_899'
    if i < 1200: return '900_1199'
    return '1200_1318'

buckets = {}
for i in idx:
    b = bucket(i)
    buckets[b] = buckets.get(b, 0) + 1

def kw(r):
    q = r['question'].lower()
    k = []
    if '$' in r['question'] or 'dollar' in q:
        k.append('money')
    if '%' in r['question']:
        k.append('percent')
    if any(w in q for w in ['miles', 'distance', 'speed', 'per hour']):
        k.append('dist_speed')
    return k

allk = {'money': 0, 'percent': 0, 'dist_speed': 0}
for r in rows:
    for c in kw(r):
        allk[c] += 1

# 前 20 在 pure 内的位置，以及它们落在原始题本哪一段
front = idx[:20]
res = {
    'rows_n': N,
    'pure_n': len(idx),
    'pure_position_bucket': buckets,
    'front20_raw_index': front,
    'front20_raw_range': [min(front), max(front)],
    'front20_raw_bucket': {bucket(i): 1 for i in front},
    'all_rows_keyword_pct': {k: round(v / N * 100, 1) for k, v in allk.items()},
}
json.dump(res, open('/home/user/Doubao/chats/38439031943973378/p800/p800_position.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
