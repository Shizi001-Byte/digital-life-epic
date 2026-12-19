# p824 A档外部锚可复算性静态核查
# 复刻 p761/p762 采集脚本的 gold_final / model_steps / model_final 口径，
# 不加载模型、不调 API：
#   1) gold_final 从题本 QP.pure[k].answer 复算，比对 p761/p762 落盘 gold_final
#   2) v4 model_final 从 p514 旧链 text 复算，比对 p762 落盘 model_final/method
#   3) v3 text 未回存，model_final 不可从文本复算，单列缺口
# 口径来源：p761_collect_v3.py / p762_collect_v4.py 第 42-71 / 44-73 行
import os, sys, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, RG)
import q509_pool as QP

D = r'\$?\d[\d,]*(?:\.\d+)?'
CHAIN = re.compile(r'(' + D + r'(?:\s*[+\-*/xX×÷]\s*' + D + r')+)\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)')

def latex_clean(s):
    s = s.replace('\\times', '*').replace('\\cdot', '*').replace('\\div', '/')
    s = s.replace('×', '*').replace('÷', '/')
    for _ in range(4):
        s2 = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', s)
        if s2 == s: break
        s = s2
    s = re.sub(r'\\text\s*\{[^{}]*\}', ' ', s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}', r' \1 ', s)
    s = s.replace('\\$', '$').replace('\\%', '%')
    s = re.sub(r'\\\[|\\\]|\\\(|\\\)', ' ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s

def norm_final(s):
    s = latex_clean(s).replace('$', ' ').replace('{', ' ').replace('}', ' ').replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()

def clean_num(s):
    return float(s.replace('$', '').replace(',', '').replace('%', '').strip())

def gold_final(ans):
    m = re.findall(r'####\s*(-?[\d,]+(?:\.\d+)?)', ans)
    return float(m[-1].replace(',', '')) if m else None

def model_steps(text):
    vals = []
    for n, line in enumerate(text.split('\n')):
        for m in CHAIN.finditer(latex_clean(line)):
            try: vals.append(dict(v=clean_num(m.group(2)), line=n+1))
            except: pass
    return vals

def model_final(text, steps):
    t = norm_final(text)
    for pat in [r'####\s*(-?[\d,]+(?:\.\d+)?)',
                r'\\boxed\s*\{([^}]*)\}',
                r'(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)',
                r'answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)']:
        ms = re.findall(pat, t, re.I)
        if ms:
            v = ms[-1].strip()
            if '/' in v: return None, 'fraction:' + v
            return float(v.replace(',', '')), 'marked'
    lines = [l for l in t.split('\n') if l.strip()]
    if lines:
        last = lines[-1]
        nums = re.findall(r'\d+(?:\.\d+)?', last)
        if nums and ('=' in last or 'answer' in last.lower()):
            return float(nums[-1]), 'last-line'
    if steps: return steps[-1]['v'], 'last-rhs'
    return None, 'none'

def near(a, b):
    if a is None and b is None: return True
    if a is None or b is None: return False
    return abs(a - b) <= 1e-6

def load_jsonl(p):
    out = {}
    for l in open(p):
        l = l.strip()
        if not l: continue
        r = json.loads(l); out[r['qid']] = r
    return out

v3 = load_jsonl(os.path.join(RG, 'p761_value_points.jsonl'))
v4 = load_jsonl(os.path.join(RG, 'p762_value_points.jsonl'))
old = {}
for l in open(os.path.join(RG, 'p514_chains.jsonl')):
    l = l.strip()
    if l:
        r = json.loads(l); old[r['qid']] = r['text']

qids = sorted(v3.keys())
report = dict(qids=len(qids), gold={}, v4_model={}, v3_model=dict(note='v3 text 未回存，model_final 不可从文本复算'))

# 1) gold_final 复算（两账同源题本）
gold_match = []
gold_mismatch = []
for k in qids:
    gf_recalc = gold_final(QP.pure[k]['answer'])
    gf_v3 = v3[k]['gold_final']; gf_v4 = v4[k]['gold_final']
    ok3 = near(gf_recalc, gf_v3); ok4 = near(gf_recalc, gf_v4)
    row = dict(recalc=gf_recalc, v3=gf_v3, v4=gf_v4, v3_ok=ok3, v4_ok=ok4)
    report['gold'][k] = row
    (gold_match if ok3 and ok4 else gold_mismatch).append(k)

# 2) v4 model_final 从旧链 text 复算
v4_match = []; v4_mismatch = []
for k in qids:
    text = old.get(k)
    if text is None:
        report['v4_model'][k] = dict(text_present=False)
        v4_mismatch.append(k); continue
    steps = model_steps(text)
    steps_last = steps[-1]['v'] if steps else None
    mf_recalc, mt_recalc = model_final(text, steps)
    mf_rec, mt_rec = v4[k]['model_final'], v4[k]['model_final_method']
    ok_val = near(mf_recalc, mf_rec)
    ok_method = (mt_recalc == mt_rec)
    lastline_step_match = near(mf_recalc, steps_last) if steps_last is not None else None
    report['v4_model'][k] = dict(text_present=True, recalc_mf=mf_recalc, recalc_method=mt_recalc,
                                 disk_mf=mf_rec, disk_method=mt_rec, ok_val=ok_val, ok_method=ok_method,
                                 steps_last=steps_last, lastline_step_match=lastline_step_match)
    if ok_val and ok_method: v4_match.append(k)
    else: v4_mismatch.append(k)

report['summary'] = dict(
    gold_match=gold_match, gold_mismatch=gold_mismatch,
    v4_model_match=v4_match, v4_model_mismatch=v4_mismatch,
    gold_n_match=len(gold_match), gold_n_mismatch=len(gold_mismatch),
    v4_n_match=len(v4_match), v4_n_mismatch=len(v4_mismatch),
)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p824_anchor_recompute.json')
json.dump(report, open(out, 'w'), ensure_ascii=False, indent=2)
print('gold match', len(gold_match), '/', len(qids), 'mismatch', gold_mismatch)
print('v4 model match', len(v4_match), '/', len(qids), 'mismatch', v4_mismatch)
for k in v4_mismatch:
    r = report['v4_model'][k]
    print('  v4 mismatch q%d' % k, 'recalc', r.get('recalc_mf'), r.get('recalc_method'),
          'disk', r.get('disk_mf'), r.get('disk_method'))
