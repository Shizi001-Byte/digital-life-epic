# p841 末值抽取行溯源台账（本地静态，不加载模型，不调 API）
# 承接 839（model_final 抽取溯源：规则复刻一致/缺陷定位）、840（gold 溯源对称补全）
# 本轮切口：在 v4 旧链 text 上复刻 model_final 抽取顺序，逐题落
#   命中分支 / 命中行号 / 原文片段 / 清洗后片段 / 复刻值 / 与 p761 mf 一致性
#   method 标签吻合度 / 兜底误触发复检（链内有 marked 标记却走 last-line）/ 行角色
# 口径边界：v3 重生成正文未回存，mf 来自 v3 链；旧链抽到另一个值记 oldchain_diff，
#   旧链缺席 v3 错值不升格为 v3 抽取幻觉（PIT-1851 载体边界）。
# 规避 PIT-1852：正则只抓宽松数字串 NUMSTR，符号/分数解析放代码侧，不写可选分组嵌套。
import os, sys, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT_JSON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p841_extract_trace.json")

NUMSTR = re.compile(r'[\d,./-]+')
NUM = re.compile(r'\d+(?:\.\d+)?')
FRAC = re.compile(r'^\d+/\d+$')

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
    for tok in ['\\[', '\\]', '\\(', '\\)']:
        s = s.replace(tok, ' ')
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s

def norm_final(s):
    s = latex_clean(s).replace('$', ' ').replace('{', ' ').replace('}', ' ').replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()

def parse_plain(t):
    t = t.strip().replace('$', '').replace('%', '').replace(',', '').strip()
    try:
        return float(t)
    except ValueError:
        return None

def answer_zone(raw, branch):
    """返回答案区文本（answer is 之后 / boxed 内 / #### 后）。"""
    cl = norm_final(raw)
    low = cl.lower()
    if 'answer is' in low:
        return cl.split('answer is', 1)[1]
    if branch == 'hash':
        return cl.split('####', 1)[1] if '####' in cl else cl
    return cl

def line_role(raw, cleaned):
    low = cleaned.lower()
    if '=' in cleaned:
        return 'equation_line'
    if 'answer' in low or '####' in raw:
        return 'answer_sentence'
    if re.search(r'\d', cleaned):
        return 'narrative'
    return 'other'

def replay(text):
    lines_raw = text.split('\n')
    marks = []
    for i, raw in enumerate(lines_raw):
        low = raw.lower()
        if '####' in raw:
            marks.append((0, 'hash', i, raw))
        if 'boxed' in low:
            marks.append((1, 'boxed', i, raw))
        if re.search(r'answer\s+is', low):
            marks.append((2, 'answer_is', i, raw))
    if marks:
        marks.sort(key=lambda x: x[0])
        _, branch, li, raw = marks[0]
        cl = norm_final(raw)
        zone = answer_zone(raw, branch)
        toks = NUMSTR.findall(zone)
        val, kind, hit_tok, defect = None, None, None, None
        for tk in toks:
            tk = tk.strip()
            if FRAC.match(tk):
                return {'branch': branch, 'line': li, 'raw': raw.strip(), 'cleaned': cl,
                        'value': None, 'kind': 'fraction', 'token': tk, 'defect': None,
                        'method': 'marked', 'role': line_role(raw, cl)}
            v = parse_plain(tk)
            if v is not None:
                val, kind, hit_tok = v, ('int' if v == int(v) else 'float'), tk
        return {'branch': branch, 'line': li, 'raw': raw.strip(), 'cleaned': cl,
                'value': val, 'kind': kind, 'token': hit_tok, 'defect': defect,
                'method': 'marked', 'role': line_role(raw, cl)}
    # 兜底 last-line：末非空行，含 = 或 answer，取 nums[-1]
    nonempty = [(i, l) for i, l in enumerate(lines_raw) if l.strip()]
    if nonempty:
        li, last = nonempty[-1]
        low = last.lower()
        if '=' in last or 'answer' in low:
            nums = NUM.findall(last)
            # 千分位缺陷检测：行内带逗号千分位，纯数字 findall 会把 65,000 切成 65/000
            defect = None
            if re.search(r'\d,\d{3}', last):
                defect = 'thousandth_split'
            if nums:
                val = float(nums[-1])
                return {'branch': 'last_line', 'line': li, 'raw': last.strip(),
                        'cleaned': norm_final(last), 'value': val,
                        'kind': 'int' if val == int(val) else 'float', 'token': nums[-1],
                        'defect': defect, 'method': 'last-line',
                        'role': line_role(last, norm_final(last))}
    return {'branch': 'none', 'line': None, 'raw': '', 'cleaned': '', 'value': None,
            'kind': None, 'token': None, 'defect': None, 'method': 'none', 'role': 'other'}

def main():
    chains = {}
    for line in open(os.path.join(RG, 'p514_chains.jsonl')):
        d = json.loads(line)
        chains[d['qid']] = d
    p761 = {}
    for line in open(os.path.join(RG, 'p761_value_points.jsonl')):
        d = json.loads(line)
        p761[d['qid']] = d

    rows = []
    counters = {'match': 0, 'match_defect': 0, 'oldchain_diff': 0,
                'oldchain_none': 0, 'fraction': 0}
    method_jitter, fallback_flag = [], []
    for qid in sorted(p761):
        src = p761[qid]
        rp = replay(chains[qid]['text'])
        mf = src['model_final']
        if rp['kind'] == 'fraction':
            verdict = 'fraction'
        elif rp['defect'] and rp['value'] is not None and mf is not None \
                and abs(rp['value'] - mf) < 1e-6:
            verdict = 'match_defect'
        elif rp['value'] is None and mf is None:
            verdict = 'match'
        elif rp['value'] is not None and mf is not None and abs(rp['value'] - mf) < 1e-6:
            verdict = 'match'
        elif rp['value'] is None and mf is not None:
            verdict = 'oldchain_none'
        else:
            verdict = 'oldchain_diff'
        counters[verdict] += 1
        method_match = (rp['method'] == src['model_final_method'])
        if not method_match:
            method_jitter.append(qid)
        marks_present = any(k in chains[qid]['text'].lower()
                             for k in ['####', 'boxed', 'answer is'])
        fallback_mis = (src['model_final_method'] == 'last-line' and marks_present
                        and rp['method'] == 'marked')
        if fallback_mis:
            fallback_flag.append(qid)
        rows.append({
            'qid': qid, 'label': src['label'], 'v4_label': src['v4_label'],
            'mf': mf, 'gf': src['gold_final'], 'p761_method': src['model_final_method'],
            'replay_branch': rp['branch'], 'replay_line': rp['line'],
            'replay_raw': rp['raw'], 'replay_cleaned': rp['cleaned'],
            'replay_value': rp['value'], 'replay_kind': rp['kind'],
            'replay_method': rp['method'], 'defect': rp['defect'],
            'line_role': rp['role'], 'verdict': verdict,
            'method_match': method_match, 'fallback_mis': fallback_mis,
            'token': rp['token'],
        })

    summary = {'questions': len(rows), 'verdict_counter': counters,
               'method_jitter_qids': method_jitter,
               'fallback_mis_qids': fallback_flag}
    with open(OUT_JSON, 'w') as f:
        json.dump({'summary': summary, 'rows': rows}, f, ensure_ascii=False, indent=2)

    print('=== p841 溯源台账 ===')
    print('questions', len(rows), 'verdict', counters)
    print('method_jitter', method_jitter)
    print('fallback_mis', fallback_flag)
    print()
    for r in rows:
        print('q%-2d [%s/%s] mf=%-8s gf=%-8s p761=%-9s replay=%s L%s %s | %s' % (
            r['qid'], r['label'], r['v4_label'], r['mf'], r['gf'],
            r['p761_method'], r['replay_branch'], r['replay_line'],
            r['verdict'], r['replay_raw'][:66]))

if __name__ == '__main__':
    main()
