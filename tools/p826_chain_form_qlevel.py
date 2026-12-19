# p826 题级断链形态台账与已采题索引
# 接 825 行级普查：把 CHAIN 未命中形态落到每题 qid，与对错标签、method 交叉；
# 另落一份已采题索引，为扩池 G2 查重（接景华 953：新卷老卷不得悄悄重题）。
# 纯本地静态，不加载模型、不调 API。
# 边界：只做形态与档位的映射计数，不下“断链导致错题”的因果结论；
# 题级档位不上提模型级，位置依据不等于归属判定。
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
        if s2 == s:
            break
        s = s2
    s = re.sub(r'\\text\s*\{[^{}]*\}', ' ', s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}', r' \1 ', s)
    s = s.replace('\\$', '$').replace('\\%', '%')
    s = re.sub(r'\\\[|\\\]|\\\(|\\\)', ' ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s

def clean_num(s):
    return float(s.replace('$', '').replace(',', '').replace('%', '').strip())

def model_steps(text):
    vals = []
    for n, line in enumerate(text.split('\n')):
        for m in CHAIN.finditer(latex_clean(line)):
            try:
                vals.append(dict(v=clean_num(m.group(2)), line=n + 1))
            except Exception:
                pass
    return vals

def miss_forms(line):
    # 返回答未命中纯算术等式行的形态标签集合；一行可叠加多标签
    forms = set()
    if CHAIN.search(latex_clean(line)):
        return forms
    if '=' not in line:
        return forms
    if '\\frac' in line or '/(' in latex_clean(line):
        forms.add('frac')
    if '%' in line:
        forms.add('percent')
    if re.search(r'/\s*[a-zA-Z]', line):
        forms.add('unit_slash')
    lhs = line.split('=')[0].strip()
    if lhs and not re.match(r'^[\$\d(]', lhs):
        forms.add('narrative_eq')
    return forms

def load_jsonl(p):
    out = {}
    for l in open(p):
        l = l.strip()
        if not l:
            continue
        r = json.loads(l)
        out[r['qid']] = r
    return out

v3 = load_jsonl(os.path.join(RG, 'p761_value_points.jsonl'))
v4 = load_jsonl(os.path.join(RG, 'p762_value_points.jsonl'))
old = {}
for l in open(os.path.join(RG, 'p514_chains.jsonl')):
    l = l.strip()
    if l:
        r = json.loads(l)
        old[r['qid']] = r['text']

qids = sorted(v4.keys())
per_q = {}
index_rows = []
form_qids = dict(frac=[], percent=[], unit_slash=[], narrative_eq=[])
chain_break_ok = []
chain_break_bad = []
clean_ok = []
clean_bad = []
mf_diff = []

for k in qids:
    text = old.get(k)
    disk = v4[k]
    mf = disk['model_final']
    method = disk['model_final_method']
    gold = disk['gold_final']
    v4lab = disk['v4_label']
    row = dict(qid=k, method=method, label=disk['label'], v4_label=v4lab,
               disk_mf=mf, gold=gold, n_steps=None, steps_last=None,
               last_line_forms=[], mid_forms=[], all_forms=[])
    if text is None:
        row['verdict'] = 'text_missing'
        per_q[str(k)] = row
        continue
    steps = model_steps(text)
    row['n_steps'] = len(steps)
    row['steps_last'] = steps[-1]['v'] if steps else None
    lines = text.split('\n')
    last = lines[-1] if lines else ''
    mid = lines[:-1]
    last_forms = set()
    mid_forms = set()
    for ln in lines:
        f = miss_forms(ln)
        if f:
            mid_forms |= f
    for ln in [last]:
        last_forms |= miss_forms(ln)
    mid_forms -= last_forms
    all_forms = sorted(last_forms | mid_forms)
    row['last_line_forms'] = sorted(last_forms)
    row['mid_forms'] = sorted(mid_forms)
    row['all_forms'] = all_forms
    for f in all_forms:
        if k not in form_qids[f]:
            form_qids[f].append(k)
    if all_forms:
        (chain_break_ok if v4lab == 'OK' else chain_break_bad).append(k)
    else:
        (clean_ok if v4lab == 'OK' else clean_bad).append(k)

    # 已采题索引：题本 + 两批末值 + 载体说明
    qitem = QP.pure[k] if k < len(QP.pure) else {}
    index_rows.append(dict(
        qid=k,
        question=qitem.get('question', ''),
        gold_final=gold,
        method=method,
        v3_mf=v3[k]['model_final'], v3_label=v3[k]['label'],
        v4_mf=mf, v4_label=v4lab,
        carriers=['v3 重生成链（正文未回存）', 'v4 旧链重放 replay=True（text 已回存）'],
        collected_round='759-826 前20顺序截断+前置形态筛选',
    ))
    if v3[k]['model_final'] != mf or v3[k]['label'] != disk['label']:
        mf_diff.append(dict(qid=k, v3_mf=v3[k]['model_final'], v3_label=v3[k]['label'],
                            v4_mf=mf, v4_label=v4lab, gold=gold))
    per_q[str(k)] = row

report = dict(
    qids=len(qids),
    form_qids={f: sorted(v) for f, v in form_qids.items()},
    chain_break=dict(ok=sorted(chain_break_ok), bad=sorted(chain_break_bad),
                     n_ok=len(chain_break_ok), n_bad=len(chain_break_bad)),
    clean=dict(ok=sorted(clean_ok), bad=sorted(clean_bad),
               n_ok=len(clean_ok), n_bad=len(clean_bad)),
    mf_diff=mf_diff,
    per_q=per_q,
)

base = os.path.dirname(os.path.abspath(__file__))
json.dump(report, open(os.path.join(base, 'p826_chain_form_qlevel.json'), 'w'),
          ensure_ascii=False, indent=2)
with open(os.path.join(base, 'p826_collected_index.jsonl'), 'w') as fh:
    for r in index_rows:
        fh.write(json.dumps(r, ensure_ascii=False) + '\n')

print('chain break OK', sorted(chain_break_ok), 'BAD', sorted(chain_break_bad))
print('clean OK', sorted(clean_ok), 'BAD', sorted(clean_bad))
print('forms', {f: sorted(v) for f, v in form_qids.items()})
print('mf diff', mf_diff)
