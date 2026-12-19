# p847_firsterr_consistency.py
# 847 轮：首个错误步标注管线内部一致性 + 复算可靠性 + 与末值对错对照台账。
# 纯本地静态，不花 API、不加载模型。
# 口径：
#  - 输入 p514_chains.jsonl（first_err/bad_counts/bad_detail/n_bad/ents）与 p761_value_points.jsonl（label/v4_label/model_final/gold_final）。
#  - 非零槽位 S = [i for i,c in enumerate(bad_counts) if c]。
#  - 一致性：n_bad == len(bad_detail) == len(S)；first_err 非空时落在 S 内且不越界；bad_detail 算式复算与落盘期望值比对。
#  - 正则只抓宽松数字串 NUMSTR，运算符/分数/解析放代码侧（规避 PIT-1852）。
import json, re, os, sys

REPORTS = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
OUT = '/home/user/Doubao/chats/38439031943973378/p847/p847_firsterr_consistency.json'

NUMSTR = re.compile(r'[\d,./-]+')
OPS = re.compile(r'[+\-xX×÷*/]')

def parse_num(s):
    return float(s.replace(',', ''))

def recompute(expr):
    # 取等号左半；返回 (status, nums, ops, value)
    left = expr.split('=')[0]
    nums = [parse_num(x) for x in NUMSTR.findall(left)]
    ops = OPS.findall(left)
    if len(nums) < 2:
        return 'parse_fail', nums, ops, None
    val = nums[0]
    for i, op in enumerate(ops):
        n = nums[i+1] if i+1 < len(nums) else None
        if n is None:
            return 'parse_fail', nums, ops, None
        if op == '+': val += n
        elif op == '-': val -= n
        elif op in ('x', 'X', '×', '*'): val *= n
        elif op == '÷' or op == '/': val /= n
    return 'ok', nums, ops, val

def load_jsonl(p):
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]

chains = {r['qid']: r for r in load_jsonl(os.path.join(REPORTS, 'p514_chains.jsonl'))}
vp = {r['qid']: r for r in load_jsonl(os.path.join(REPORTS, 'p761_value_points.jsonl'))}

per = []
for qid in sorted(chains):
    c = chains[qid]
    v = vp.get(qid, {})
    bc = c.get('bad_counts') or []
    S = [i for i, x in enumerate(bc) if x]
    fe = c.get('first_err')
    n_bad = c.get('n_bad')
    bd = c.get('bad_detail') or []
    n_steps = c.get('n_steps')

    checks = {}
    # 字段完整性
    checks['missing_field'] = [k for k in ('first_err', 'bad_counts', 'bad_detail', 'n_bad', 'ents') if k not in c]
    # 计数一致性
    checks['n_bad_eq_detail'] = (n_bad == len(bd))
    checks['detail_eq_slots'] = (len(bd) == len(S))
    checks['n_bad_eq_slots'] = (n_bad == len(S))
    # first_err 落点
    if fe is None:
        checks['fe_state'] = 'none'
        checks['fe_in_slots'] = (len(S) == 0)
        checks['fe_out_of_range'] = False
    else:
        checks['fe_state'] = 'value'
        checks['fe_in_slots'] = (fe in S)
        checks['fe_out_of_range'] = not (0 <= fe <= n_steps)
    # 槽位长度口径
    checks['counts_len'] = len(bc)
    checks['counts_len_minus_nsteps'] = len(bc) - n_steps
    # bad_detail 复算
    recompute_rows = []
    for row in bd:
        inner = row[0] if (isinstance(row, list) and row and isinstance(row[0], list)) else row
        expr, expected = inner[0], inner[1]
        status, nums, ops, val = recompute(expr)
        if status == 'ok' and expected is not None:
            consistent = abs(val - float(expected)) <= 1e-6
        else:
            consistent = None
        recompute_rows.append({
            'expr': expr, 'expected': expected, 'nums': nums, 'ops': ops,
            'recomputed': val, 'status': status, 'consistent': consistent,
        })

    per.append({
        'qid': qid,
        'n_steps': n_steps,
        'n_steps_line': c.get('n_steps_line'),
        'first_err': fe,
        'bad_counts': bc,
        'n_bad': n_bad,
        'slots': S,
        'checks': checks,
        'recompute': recompute_rows,
        'flagged': len(S) > 0,
        'v3_label': v.get('label'),
        'v4_label': v.get('v4_label'),
        'model_final': v.get('model_final'),
        'gold_final': v.get('gold_final'),
    })

# 2x2 对照（按 v4_label）
matrix = {'OK': {'flagged': 0, 'unflagged': 0},
          'BAD': {'flagged': 0, 'unflagged': 0},
          'UNJ': {'flagged': 0, 'unflagged': 0}}
for r in per:
    lab = r['v4_label'] or 'UNJ'
    matrix[lab]['flagged' if r['flagged'] else 'unflagged'] += 1

# 复算汇总
recomp = {'consistent': 0, 'inconsistent': 0, 'parse_fail': 0, 'none_expected': 0}
for r in per:
    for x in r['recompute']:
        if x['status'] == 'parse_fail':
            recomp['parse_fail'] += 1
        elif x['expected'] is None:
            recomp['none_expected'] += 1
        elif x['consistent']:
            recomp['consistent'] += 1
        else:
            recomp['inconsistent'] += 1

# 内部一致性失败项
internal_fail = [{'qid': r['qid'], 'checks': r['checks']} for r in per
                 if not (r['checks']['n_bad_eq_detail'] and r['checks']['detail_eq_slots']
                         and r['checks']['n_bad_eq_slots'] and r['checks']['fe_in_slots']
                         and not r['checks']['fe_out_of_range'] and not r['checks']['missing_field'])]

summary = {
    'n_questions': len(per),
    'flagged_qids': [r['qid'] for r in per if r['flagged']],
    'unflagged_qids': [r['qid'] for r in per if not r['flagged']],
    'matrix_v4label': matrix,
    'recompute_summary': recomp,
    'internal_fail': internal_fail,
    'counts_len_minus_nsteps_dist': {},
}
for r in per:
    d = str(r['checks']['counts_len_minus_nsteps'])
    summary['counts_len_minus_nsteps_dist'][d] = summary['counts_len_minus_nsteps_dist'].get(d, 0) + 1

json.dump({'summary': summary, 'per': per}, open(OUT, 'w', encoding='utf-8'),
          ensure_ascii=False, indent=2)
print('summary:', json.dumps(summary, ensure_ascii=False, indent=2))
