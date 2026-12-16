# 758 轮：CoT 形态台账 —— 量“换行切步”到底靠不靠得住
# 口径：p514_chains.jsonl 的 20 条生成文本，逐条按四种形态打标
# 形态定义：LE=LaTeX显示式(\[ \] 或 \frac)；CODE=代码块/print；REP=同句复读>=3 次；PARA=有空行分段
import json, re, sys, os
D = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
os.chdir(D); sys.path.insert(0, '.')

recs = [json.loads(l) for l in open('p514_chains.jsonl') if l.strip()]

# 金标侧：重建 qid 映射（q509_pool 的 pure 池下标）
from q508_fill2 import rows, steps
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
print('pure pool n =', len(pure))

NUM = r'-?\$?[\d,]+(?:\.\d+)?(?:\s*/\s*\d+)?'
def nums_after_last_eq(line):
    """取该行最后一个等号右边的第一个数（等号链 a=b=c 取最后一段）"""
    segs = line.split('=')
    if len(segs) < 2:
        return None
    for seg in reversed(segs[1:]):
        m = re.search(NUM, seg)
        if m and re.search(r'\d', m.group(0)):
            val = m.group(0).replace('$', '').replace(',', '').replace(' ', '')
            return val
    return None

def form_of(text):
    f = []
    if re.search(r'\\\[|\\\(|\\frac', text): f.append('LE')
    if '```' in text or re.search(r'\bprint\(', text) or re.search(r'\bdeposit|def \w+\(', text): f.append('CODE')
    # 复读：同一非空行出现>=3 次，或同句片段重复
    lines = [l.strip() for l in text.split('\n') if l.strip()]
    rep = 0
    for l in set(lines):
        if len(l) > 8 and lines.count(l) >= 3:
            rep = max(rep, lines.count(l))
    if re.search(r'(The answer is[^.]*\s*){3,}', text):
        rep = max(rep, len(re.findall(r'The answer is', text)))
    if rep: f.append('REP')
    if any(not l.strip() for l in text.split('\n')): f.append('PARA')
    return f, rep

rows_out = []
for r in recs:
    qid = r['qid']; t = r['text']
    gold = pure[qid]['answer']
    g_com = len(re.findall(r'<<', gold))
    g_steps = len(steps(gold))
    f, rep = form_of(t)
    lines = t.split('\n')
    nonblank = [l for l in lines if l.strip()]
    # 值事件：每行末一个等号右边的新值，连续重复折叠
    ev, last = [], None
    for l in nonblank:
        v = nums_after_last_eq(l)
        if v is None: continue
        if v == last: continue
        ev.append(v); last = v
    # 去掉纯答案宣告行（The answer is / \boxed）
    ev_clean = [v for v, l in zip(ev, [l for l in nonblank if nums_after_last_eq(l)]) if not re.search(r'The answer is|\\boxed', l)]
    rows_out.append(dict(qid=qid, forms=f, rep=rep, n_punct=r['n_steps'], n_line=r['n_steps_line'],
                         n_nonblank=len(nonblank), n_blank=len(lines)-len(nonblank),
                         n_val_event=len(ev), n_val_clean=len(ev_clean),
                         gold_comment=g_com, gold_steps=g_steps))

print(f"{'qid':>3} {'形态':<12} {'punct':>5} {'line':>4} {'非空':>4} {'值事件':>6} {'净值':>4} {'金标^':>5} {'金标行':>5}")
for x in rows_out:
    print(f"{x['qid']:>3} {','.join(x['forms']) or '-':<12} {x['n_punct']:>5} {x['n_line']:>4} {x['n_nonblank']:>4} {x['n_val_event']:>6} {x['n_val_clean']:>4} {x['gold_comment']:>5} {x['gold_steps']:>5}")

# 汇总
from collections import Counter
c = Counter()
for x in rows_out:
    if x['forms']: c.update(x['forms'])
    else: c['PLAIN'] += 1
print('\n形态计数(可多重):', dict(c))
print('行数=值事件数(非空行都产出新值)的条数:', sum(1 for x in rows_out if x['n_nonblank'] == x['n_val_event']))
print('punct 与 line 不一致的条数:', sum(1 for x in rows_out if x['n_punct'] != x['n_line']))
import statistics
for k in ('n_punct', 'n_line', 'n_nonblank', 'n_val_clean', 'gold_comment', 'gold_steps'):
    v = [x[k] for x in rows_out]
    print(f'{k}: mean={statistics.mean(v):.2f} median={statistics.median(v)} sum={sum(v)}')
json.dump(rows_out, open('p758_form_ledger.json', 'w'), ensure_ascii=False, indent=1)
print('saved p758_form_ledger.json')
