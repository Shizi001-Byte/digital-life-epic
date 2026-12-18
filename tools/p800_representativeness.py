# 800 轮：前 20 题在 pure 池内的代表性分布静态核查
# 复用 q508_fill2 的 rows/steps/label_sample，按 q509_pool 同样正则重建 pure 池
# 对照前 20 与全体 514 的 gold 步数、末答案量级、题型 kind、题面关键词
# 纯本地静态，不调 API，不加载模型
import json, re, sys, statistics
sys.path.insert(0, '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning')
from q508_fill2 import rows, steps, label_sample

MUL = re.compile(r'(?<=[\d)])\s*[xX]\s*\$?(?=(?:\d|\.\d|\())')
LET = re.compile(r"(?<![a-z])let\s+[A-Za-z](?![a-z])|if we let|substituting")
VAR = re.compile(r'\b\d+[a-zA-Z]\b(?!\w)|\b[a-zA-Z]\s*[+\-*/]\s*[\d(]')

def is_alg3(row):
    hit = 0
    for ln in steps(row['answer']):
        s = MUL.sub('*', ln)
        if re.search(r'(?<![a-z])[xX](?![a-z])', s) or LET.search(ln.lower()) or VAR.search(s):
            hit += 1
    return hit

pool = [r for r in rows if 4 <= len(steps(r['answer'])) <= 6]
pure = [r for r in pool if is_alg3(r) == 0]
front20 = pure[:20]

def gold_tail(row):
    return row['answer'].split('####')[-1].strip()

def tail_val(t):
    m = re.fullmatch(r'(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)', t)
    if m:
        a = float(m.group(1)); b = float(m.group(2))
        if b != 0:
            return a / b, 'frac'
    t2 = t.replace(',', '').replace('$', '').replace('%', '').strip()
    try:
        return float(t2), 'num'
    except Exception:
        return None, 'nonnum'

def answer_bin(v):
    if v is None:
        return 'nonnum'
    if v < 10:
        return 'lt10'
    if v < 100:
        return '10_99'
    if v < 1000:
        return '100_999'
    return 'ge1000'

def kind_counts(row):
    out = {'ann': 0, 'arith': 0, 'mirror': 0, 'unknown': 0}
    for x in label_sample(row):
        out[x['kind']] = out.get(x['kind'], 0) + 1
    return out

def keyword_class(row):
    q = row['question'].lower()
    cls = []
    if '$' in row['question'] or 'dollar' in q:
        cls.append('money')
    if 'years old' in q:
        cls.append('age')
    if '%' in row['question']:
        cls.append('percent')
    if 'fraction' in q:
        cls.append('fraction')
    if any(w in q for w in ['miles', 'distance', 'speed', 'per hour']):
        cls.append('dist_speed')
    return cls

def summarize(rows_):
    n = len(rows_)
    nsteps = [len(steps(r['answer'])) for r in rows_]
    vals = [tail_val(gold_tail(r)) for r in rows_]
    vv = [v for v, k in vals if v is not None]
    bins = {}
    for v, k in vals:
        b = answer_bin(v)
        bins[b] = bins.get(b, 0) + 1
    kc = {'ann': 0, 'arith': 0, 'mirror': 0, 'unknown': 0}
    for r in rows_:
        c = kind_counts(r)
        for k in kc:
            kc[k] += c[k]
    kw = {'money': 0, 'age': 0, 'percent': 0, 'fraction': 0, 'dist_speed': 0}
    for r in rows_:
        for c in keyword_class(r):
            kw[c] += 1
    tot_kind = sum(kc.values())
    return {
        'n': n,
        'nsteps_mean': round(statistics.mean(nsteps), 3),
        'nsteps_median': statistics.median(nsteps),
        'nsteps_dist': {str(i): nsteps.count(i) for i in sorted(set(nsteps))},
        'tail_val_mean': round(statistics.mean(vv), 3) if vv else None,
        'tail_val_median': statistics.median(vv) if vv else None,
        'tail_bin': bins,
        'tail_nonnum': sum(1 for v, k in vals if k == 'nonnum' or v is None),
        'kind_counts': kc,
        'kind_per': {k: round(kc[k] / tot_kind * 100, 2) for k in kc},
        'keyword': kw,
    }

res = {
    'pool_n': len(pool),
    'pure_n': len(pure),
    'front20': summarize(front20),
    'pure_all': summarize(pure),
}

# 前 20 题面与 gold tail 落盘，便于和 chains 前 20 对位核验身份
res['front20_identity'] = [
    {'idx': i, 'q_head': r['question'][:48], 'gold_tail': gold_tail(r)}
    for i, r in enumerate(front20)
]

json.dump(res, open('/home/user/Doubao/chats/38439031943973378/p800/p800_representativeness.json', 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
