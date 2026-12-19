#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p845_fence_miss_reason.py
845 轮：chain_only 漏采行角色与 vp 围栏根因静态探针。

承接 844 两载体 mf 路径对账：chain_only 四题 q6/q7/q8/q9（mf 链文本命中、vp 围栏无）。
本轮下钻：mf 命中行落在哪一层，vp 围栏为什么漏采，漏采根因先分左部形态 / 右值形态。

口径（纯本地静态，不调 API、不加载模型）：
- 围栏命中行以采集落盘 vp 为准（p762 vp.line / vp.value），本探针不重跑 CHAIN 围栏正则；
  CHAIN 口径见 p762_collect_v4.py 第 24-40 行（左部纯算术数字链、右值裸数字可选小数）。
- 行 status：chain_hit（vp 落盘行）/ missed_eq（候选等式行、围栏未收）/ narr_plain（叙述句）。
- missed_eq 根因分层：lhs_frac（左部 frac 括号开头）/ lhs_text（左部混单位/文字）/
  lhs_plain（左部纯文字）/ rhs_percent（右值带百分号）/ rhs_unit（右值带单位文字）/ other。
- 行角色 role：boxed / answer_mark / eq / stem(L1) / narr；mf_hit 为 mf 容差 1e-6 命中该行数字集合。
- 只记现象与根因分层，不下"哪端对"结论；v3 正文未回存。
"""
import json, re, os

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAIN_F = os.path.join(REP, "p514_chains.jsonl")
VP1_F = os.path.join(REP, "p761_value_points.jsonl")
VP2_F = os.path.join(REP, "p762_value_points.jsonl")
OUT_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p845_fence_miss_reason.json")

TOL = 1e-6

# 宽松数字串（PIT-1852 规避：只抓数字/逗号/小数点，$ 与解析放代码侧）
NUMSTR = re.compile(r'[\d,./-]+')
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
    s = re.sub(r'\\\[|\\\]|\\\(|\\\)', ' ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s


def nums_in_line(line):
    out = []
    for raw in NUMSTR.findall(line):
        r = raw.replace(',', '').strip()
        if not r or FRAC.match(r):
            continue
        try:
            out.append(float(r))
        except ValueError:
            pass
    return out


def miss_reason(raw, clean):
    """候选等式行未被围栏收录时的根因分层。"""
    if '=' not in clean:
        return None
    lhs, rhs = clean.split('=', 1)
    lhs, rhs = lhs.strip(), rhs.strip()
    if lhs.startswith('('):
        return 'lhs_frac'
    if re.search(r'[A-Za-z]', lhs):
        return 'lhs_text'
    if not re.search(r'\d', lhs):
        return 'lhs_plain'
    if '%' in rhs:
        return 'rhs_percent'
    if re.search(r'[A-Za-z]', rhs):
        return 'rhs_unit'
    return 'other'


def role_of(raw, line_no):
    if '\\boxed' in raw:
        return 'boxed'
    low = raw.lower()
    if 'answer is' in low or 'so the answer' in low or '####' in low:
        return 'answer_mark'
    if '=' in raw:
        return 'eq'
    if line_no == 1:
        return 'stem'
    return 'narr'


def load(f):
    d = {}
    for line in open(f):
        r = json.loads(line)
        d[r['qid']] = r
    return d


def main():
    chains = load(CHAIN_F)
    v1 = load(VP1_F)
    v2 = load(VP2_F)

    rows = []
    miss_counter = {}
    for q in sorted(chains):
        text = chains[q]['text']
        a, b = v1[q], v2[q]
        mf = a.get('model_final')
        vp_lines = sorted(x['line'] for x in b['vp'])
        vp_value_by_line = {}
        for x in b['vp']:
            vp_value_by_line.setdefault(x['line'], []).append(x['value'])
        chain_hit_lines = list(vp_lines)
        line_rows = []
        for i, raw in enumerate(text.split('\n'), 1):
            nums = nums_in_line(raw)
            mf_hit = mf is not None and any(abs(n - mf) <= TOL for n in nums)
            if i in vp_value_by_line:
                status = 'chain_hit'
                reason = None
                hits = vp_value_by_line[i]
            else:
                reason = miss_reason(raw, latex_clean(raw))
                if reason is None:
                    status = 'narr_plain'
                else:
                    status = 'missed_eq'
                    miss_counter[reason] = miss_counter.get(reason, 0) + 1
                hits = []
            line_rows.append({
                'line': i,
                'role': role_of(raw, i),
                'status': status,
                'miss_reason': reason,
                'mf_hit': mf_hit,
                'hits': hits,
                'raw': raw.strip()[:120],
            })
        mf_hit_lines = [lr['line'] for lr in line_rows if lr['mf_hit']]
        rows.append({
            'qid': q,
            'label': a.get('label'),
            'v4_label': b.get('v4_label'),
            'gold_final': a.get('gold_final'),
            'mf': mf,
            'method': a.get('model_final_method'),
            'vp_lines': vp_lines,
            'chain_hit_lines': chain_hit_lines,
            'vp_chain_match': vp_lines == chain_hit_lines,
            'vp_chain_diff': {'vp_only': sorted(set(vp_lines) - set(chain_hit_lines)),
                              'chain_only': sorted(set(chain_hit_lines) - set(vp_lines))},
            'mf_hit_lines': mf_hit_lines,
            'lines': line_rows,
        })

    # chain_only 四题（844 台账）：q6/q7/q8/q9
    chain_only_qids = [6, 7, 8, 9]
    co_detail = []
    for r in rows:
        if r['qid'] in chain_only_qids:
            co_detail.append({
                'qid': r['qid'], 'label': r['label'], 'mf': r['mf'],
                'vp_lines': r['vp_lines'], 'chain_hit_lines': r['chain_hit_lines'],
                'missed_eq': [{'line': l['line'], 'reason': l['miss_reason'],
                               'role': l['role'], 'mf_hit': l['mf_hit'], 'raw': l['raw']}
                              for l in r['lines'] if l['status'] == 'missed_eq'],
                'mf_hit_lines': r['mf_hit_lines'],
            })

    summary = {
        'questions': len(rows),
        'vp_chain_match': sum(1 for r in rows if r['vp_chain_match']),
        'vp_chain_mismatch': [r['qid'] for r in rows if not r['vp_chain_match']],
        'miss_reason_counter': miss_counter,
        'chain_only_qids': chain_only_qids,
        'chain_only_detail': co_detail,
    }
    json.dump({'summary': summary, 'rows': rows}, open(OUT_F, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
