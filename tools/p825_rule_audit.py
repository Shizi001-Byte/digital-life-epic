# p825 规则正确性分层静态核查
# 接 824 两层可验性：落盘忠实于规则之后，再核规则本身有没有把最终答案抽对。
# 复刻 p762 采集脚本口径，不加载模型、不调 API。
# 分层要点：
#   marked 通道：对照尺是原文最终答案标记（井号/方框/answer is），不用 CHAIN 链末值判对错；
#   last-line 通道：兜底分支对照 CHAIN 链末值，另查千分位切碎与链未匹配；
#   fraction 通道：分数形态单列，不抽数值。
# 另做 CHAIN 漏匹配形态普查：分式、百分号、单位斜杠、叙述式等式。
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

def norm_final(s):
    s = latex_clean(s).replace('$', ' ').replace('{', ' ').replace('}', ' ').replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()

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

def marked_hits(t):
    # 返回到达的标记类型与抽出值，按采集脚本顺序：井号、方框、answer is
    hits = []
    m = re.findall(r'####\s*(-?[\d,]+(?:\.\d+)?)', t)
    if m:
        hits.append(('hash', clean_num(m[-1])))
    m = re.findall(r'\\boxed\s*\{([^}]*)\}', t)
    if m:
        v = m[-1].strip()
        if '/' not in v:
            hits.append(('boxed', clean_num(v)))
    m = re.findall(r'(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)', t, re.I)
    if m:
        v = m[-1].strip()
        if '/' not in v:
            hits.append(('answer_is', clean_num(v)))
    return hits

def raw_numbers_with_comma(line):
    # 保留逗号时该行的千分位整数片段
    return re.findall(r'\d{1,3}(?:,\d{3})+', line)

def split_fragments(line):
    # norm 去逗号后该行数字片段
    t = norm_final(line)
    return re.findall(r'\d+(?:\.\d+)?', t)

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
report = dict(qids=len(qids), per_q={}, summary={})

marked_ok = []
marked_suspect = []
lastline_ok = []
lastline_step_missing = []
lastline_mismatch = []
fraction_q = []
chain_miss = dict(frac=0, percent=0, unit_slash=0, narrative_eq=0)

for k in qids:
    text = old.get(k)
    disk = v4[k]
    mf = disk['model_final']
    method = disk['model_final_method']
    row = dict(method=method, disk_mf=mf, gold=disk['gold_final'],
               label=disk['label'], v4_label=disk['v4_label'])
    if text is None:
        row['verdict'] = 'text_missing'
        report['per_q'][str(k)] = row
        continue

    t = norm_final(text)
    steps = model_steps(text)
    steps_last = steps[-1]['v'] if steps else None
    row['n_steps'] = len(steps)
    row['steps_last'] = steps_last

    if method == 'marked':
        hits = marked_hits(t)
        row['marked_types'] = [h[0] for h in hits]
        row['marked_values'] = [h[1] for h in hits]
        if not hits:
            row['verdict'] = 'marked_but_no_marker'
            marked_suspect.append(k)
        else:
            last_hit_val = hits[-1][1]
            if mf is not None and abs(last_hit_val - mf) <= 1e-6:
                row['verdict'] = 'marked_anchor_ok'
                marked_ok.append(k)
            else:
                row['verdict'] = 'marked_value_mismatch'
                marked_suspect.append(k)
        # steps_last 仅参考，不作 marked 对错对照
        row['steps_last_is_ref_only'] = True

    elif method == 'last-line':
        lines = [ln for ln in t.split('\n') if ln.strip()]
        last = lines[-1] if lines else ''
        has_eq = '=' in last
        has_ans = 'answer' in last.lower()
        row['last_line'] = last
        row['last_line_has_eq'] = has_eq
        row['last_line_has_answer'] = has_ans
        raw_comma = raw_numbers_with_comma(latex_clean(text.split('\n')[-1]))
        frags = split_fragments(last)
        row['comma_int_in_last_raw'] = raw_comma
        row['last_line_nums'] = frags
        chopped = len(raw_comma) > 0 and len(frags) > len(raw_comma)
        row['thousand_sep_chopped'] = chopped
        if steps_last is None:
            row['verdict'] = 'lastline_step_missing'
            lastline_step_missing.append(k)
        elif mf is not None and abs(mf - steps_last) <= 1e-6:
            row['verdict'] = 'lastline_matches_steps'
            lastline_ok.append(k)
        else:
            row['verdict'] = 'lastline_mismatch_steps'
            lastline_mismatch.append(k)

    elif str(method).startswith('fraction'):
        row['verdict'] = 'fraction_separate'
        fraction_q.append(k)
    else:
        row['verdict'] = 'other'

    # CHAIN 漏匹配形态普查：扫未命中的含等号行
    for ln in text.split('\n'):
        if '=' not in ln:
            continue
        if CHAIN.search(latex_clean(ln)):
            continue
        if '\\frac' in ln or '/(' in latex_clean(ln):
            chain_miss['frac'] += 1
        if '%' in ln:
            chain_miss['percent'] += 1
        if re.search(r'/\s*[a-zA-Z]', ln):
            chain_miss['unit_slash'] += 1
        lhs = ln.split('=')[0].strip()
        if lhs and not re.match(r'^[\$\d(]', lhs):
            chain_miss['narrative_eq'] += 1

    report['per_q'][str(k)] = row

report['summary'] = dict(
    marked_ok=marked_ok, marked_suspect=marked_suspect,
    lastline_ok=lastline_ok, lastline_step_missing=lastline_step_missing,
    lastline_mismatch=lastline_mismatch, fraction_q=fraction_q,
    chain_miss=chain_miss,
    n_marked_ok=len(marked_ok), n_marked_suspect=len(marked_suspect),
    n_lastline_ok=len(lastline_ok), n_lastline_step_missing=len(lastline_step_missing),
    n_lastline_mismatch=len(lastline_mismatch), n_fraction=len(fraction_q),
)

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p825_rule_audit.json')
json.dump(report, open(out, 'w'), ensure_ascii=False, indent=2)
print('marked ok', len(marked_ok), 'suspect', len(marked_suspect), marked_suspect)
print('lastline ok', len(lastline_ok), 'step_missing', len(lastline_step_missing),
      'mismatch', len(lastline_mismatch), lastline_mismatch)
print('fraction', fraction_q)
print('chain miss', chain_miss)
