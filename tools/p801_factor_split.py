# 801 补：拆「筛子」与「顺序截断」两因子对前 20 题材富集的各自贡献
# 纯本地静态，不加载模型，不花 API。
# 口径沿用 q509_pool.py：pool=4-6 步；pure=pool 且 alg 命中数 0。
# 分组：G1 全体 1319；G2 pure 全体 514（只过筛子）；G3 原始前 63 题（只顺序截断，不过筛子）；
#       G4 原始前 63 且进 pure；G5 pure 顺序前 20（实际采样）。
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

def is_pure(r):
    return 4 <= len(steps(r['answer'])) <= 6 and alg(r) == 0

def kw(r):
    q = r['question'].lower()
    k = set()
    if '$' in r['question'] or 'dollar' in q or 'cent' in q:
        k.add('money')
    if '%' in r['question'] or 'percent' in q:
        k.add('percent')
    if any(w in q for w in ['miles', 'distance', 'speed', 'per hour', 'kilometer', 'km ']):
        k.add('dist_speed')
    if re.search(r'\bage\b', q) or 'years old' in q:
        k.add('age')
    tail = r['answer'].split('####')[-1].strip()
    if '/' in tail:
        k.add('fraction_tail')
    return k

N = len(rows)
pure_idx = [i for i, r in enumerate(rows) if is_pure(r)]
front_cut = 63  # 800 实测前 20 最大原始下标 63

groups = {
    'G1_all': list(range(N)),
    'G2_pure_all': pure_idx,
    'G3_raw_front63': [i for i in range(front_cut + 1)],
    'G4_front63_pure': [i for i in pure_idx if i <= front_cut],
    'G5_pure_front20': pure_idx[:20],
}
# G3 里被筛掉的（前 63 非 pure）
G3_dropped = [i for i in range(front_cut + 1) if not is_pure(rows[i])]
groups['G6_front63_dropped'] = G3_dropped

KEYS = ['money', 'percent', 'dist_speed', 'age', 'fraction_tail']

def tally(idx_list):
    n = len(idx_list)
    cnt = {k: 0 for k in KEYS}
    multi = 0
    for i in idx_list:
        ks = kw(rows[i])
        if len(ks) > 1:
            multi += 1
        for k in ks:
            cnt[k] += 1
    pct = {k: round(cnt[k] / n * 100, 1) if n else None for k in KEYS}
    return {'n': n, 'count': cnt, 'pct': pct, 'multi_tag_n': multi}

res = {g: tally(ix) for g, ix in groups.items()}
# 步数对照（各分组）
def step_tally(idx_list):
    steps_len = [len(steps(rows[i]['answer'])) for i in idx_list]
    return {'n': len(steps_len), 'mean': round(sum(steps_len) / len(steps_len), 3) if steps_len else None,
            'min': min(steps_len) if steps_len else None, 'max': max(steps_len) if steps_len else None}
res['_steps'] = {g: step_tally(ix) for g, ix in groups.items()}

out = '/home/user/Doubao/chats/38439031943973378/p801/p801_factor_split.json'
json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
