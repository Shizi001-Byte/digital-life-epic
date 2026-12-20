# p855 last-line 兜底路径末行数字候选与取值稳健性核查（纯本地静态，不加载模型）
# 对称 854：854 核 marked 13 道末候选位置；本轮核 last-line 兜底分支（6 道 + fraction q11 背景）。
# 复刻上游 p762_collect_v4.py 的 latex_clean / norm_final；正则只抓宽松数字串，解析放代码侧（规避 PIT-1852）。
# 输入：p762_value_points.jsonl（method/mf/gold/v4_label/vp）+ p514_chains.jsonl（raw text），按 qid 对齐。
import os, sys, json, re

RG = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
P762 = os.path.join(RG, 'p762_value_points.jsonl')
P514 = os.path.join(RG, 'p514_chains.jsonl')
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'p855_lastline_robust.json')

LOOSE = re.compile(r'[\d,./-]+')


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


def parse_num(tok):
    # 解析宽松串：剥首尾符号/斜杠分段；小数/整数；分数/百分号不在此兜底口径内，返回 None
    t = tok.strip(' ./-')
    if '/' in t:
        return None
    try:
        return float(t)
    except ValueError:
        return None


def is_num_core(core):
    # 代码侧判断整数/小数（规避 PIT-1852：正则不放可选分组嵌套）
    c = core[1:] if core.startswith('-') else core
    if '.' in c:
        a, b = c.split('.', 1)
        return a.isdigit() and b.isdigit()
    return c.isdigit()


def nums_of(text):
    # 复刻上游 findall 口径：整数/小数；宽松串先抓再过滤纯数字部分
    out = []
    for tok in LOOSE.findall(text):
        core = tok.replace(',', '')
        if is_num_core(core):
            out.append(core)
    return out


def fnum(x):
    return None if x is None else round(float(x), 6)


p762 = {json.loads(l)['qid']: json.loads(l) for l in open(P762)}
p514 = {json.loads(l)['qid']: json.loads(l) for l in open(P514)}

results = []
for qid in sorted(p762.keys()):
    r = p762[qid]
    chain = p514.get(qid)
    raw = chain['text'] if chain else ''
    method = r.get('model_final_method')
    mf = fnum(r.get('model_final'))
    gold = fnum(r.get('gold_final'))
    v4 = r.get('v4_label')
    n_vp = len(r.get('vp', []))

    # A. raw 层真实换行
    raw_lines = [l for l in raw.split('\n') if l.strip()]
    raw_last = raw_lines[-1].strip() if raw_lines else ''
    raw_last_nums = nums_of(raw_last)
    raw_right = parse_num(raw_last_nums[-1]) if raw_last_nums else None

    # B. 折叠层（norm_final 后行界已吞）
    t = norm_final(raw)
    folded_lines = [l for l in t.split('\n') if l.strip()]
    folded_last = folded_lines[-1] if folded_lines else ''
    folded_nums = nums_of(t)
    folded_right = parse_num(folded_nums[-1]) if folded_nums else None
    cond_eq = '=' in folded_last
    cond_ans = 'answer' in folded_last.lower()

    # 千分位裂段：raw 里原始逗号数字串（宽松串抓取，代码侧判含逗号）
    comma_segs = [tok for tok in LOOSE.findall(raw) if ',' in tok and is_num_core(tok.replace(',', ''))]

    rec = {
        'qid': qid, 'method': method, 'mf': mf, 'gold': gold, 'v4': v4, 'n_vp': n_vp,
        'n_raw_lines': len(raw_lines), 'n_folded_lines': len(folded_lines),
        'raw_last': raw_last[:160], 'raw_last_nums': raw_last_nums,
        'raw_right': fnum(raw_right),
        'folded_nums': folded_nums, 'folded_right': fnum(folded_right),
        'cond_eq': cond_eq, 'cond_answer': cond_ans,
        'comma_segs_raw': comma_segs,
        'pick_eq_mf': (folded_right == mf) if (folded_right is not None and mf is not None) else None,
        'pick_eq_raw_right': (folded_right == fnum(raw_right)) if (folded_right is not None and raw_right is not None) else None,
        'raw_right_eq_mf': (fnum(raw_right) == mf) if (raw_right is not None and mf is not None) else None,
        'raw_right_in_folded': raw_last_nums[-1] if raw_last_nums else None,
    }
    results.append(rec)

lastline = [x for x in results if x['method'] == 'last-line']
summary = {
    'n_total': len(results),
    'method_counter': {},
    'lastline_qids': [x['qid'] for x in lastline],
    'folded_single_line': sum(1 for x in lastline if x['n_folded_lines'] == 1),
    'cond_eq_all_true': all(x['cond_eq'] for x in lastline),
    'pick_eq_mf': {x['qid']: x['pick_eq_mf'] for x in lastline},
    'pick_eq_raw_right': {x['qid']: x['pick_eq_raw_right'] for x in lastline},
    'raw_right_eq_mf': {x['qid']: x['raw_right_eq_mf'] for x in lastline},
    'comma_qids': [x['qid'] for x in lastline if x['comma_segs_raw']],
}
for x in results:
    summary['method_counter'][x['method']] = summary['method_counter'].get(x['method'], 0) + 1

out = {'summary': summary, 'records': results}
json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=1)
print('method_counter', summary['method_counter'])
print('lastline_qids', summary['lastline_qids'])
print('folded_single_line', summary['folded_single_line'], '/', len(lastline))
print('cond_eq_all_true', summary['cond_eq_all_true'])
print('pick_eq_mf', summary['pick_eq_mf'])
print('pick_eq_raw_right', summary['pick_eq_raw_right'])
print('raw_right_eq_mf', summary['raw_right_eq_mf'])
print('comma_qids', summary['comma_qids'])
for x in lastline:
    print('q%d mf=%s gold=%s raw_right=%s folded_right=%s raw_nums=%s' % (
        x['qid'], x['mf'], x['gold'], x['raw_right'], x['folded_right'], x['raw_last_nums']))
