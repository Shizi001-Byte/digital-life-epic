#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p846_rhs_form_split.py
846 轮：等式行左部 / 右值形态双端独立分层静态探针（修订版）。

承接 845：上轮漏采根因先分左部形态，右值形态被左部原因吞掉未单列。本轮把左部、
右部拆成两套互不从属的判定，并把代码块变量赋值单列，看清：
1) 围栏命中行右值主体是否以裸数字为主（CHAIN 口径预期）；
2) 漏采行右值形态分布（% / 单位后缀 / boxed / 分数 / 美元 / 叙述句数值）；
3) 左部不合格与右部不合格各占多少，不互相覆盖。

口径（纯本地静态，不调 API、不加载模型）：
- 围栏命中行以采集落盘 vp 为准（p762 vp.line），本探针不重跑 CHAIN 围栏正则；
  CHAIN 口径见 p762_collect_v4.py 第 24-40 行（左部连续 D-op-D 链、右值裸数字）。
- 行 status：chain_hit（vp 落盘行）/ missed_eq（算术等式行围栏未收）/
  code_var（代码块内变量赋值行，口径边界不计等式漏采）/ narr_plain（无等号）。
- 左部 lhs_form：lhs_frac / lhs_var / lhs_text / lhs_plain / lhs_empty。
- 右部 rhs_form 主体：rhs_boxed / rhs_percent / rhs_fraction / rhs_dollar /
  rhs_plain / rhs_text / rhs_empty；suffix_unit 记右值是否带文字单位后缀（与主体分开）。
- 只记现象分层，不下"哪端对"结论；v3 正文未回存。

PIT-1852 规避：正则只抓宽松数字串 NUMSTR 与标识符串，分数/负号解析放代码侧；
不出现可选分组嵌套序列。
"""
import json, re, os

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAIN_F = os.path.join(REP, "p514_chains.jsonl")
VP1_F = os.path.join(REP, "p761_value_points.jsonl")
VP2_F = os.path.join(REP, "p762_value_points.jsonl")
OUT_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p846_rhs_form_split.json")

TOL = 1e-6
NUMSTR = re.compile(r'[\d,./-]+')
FRAC = re.compile(r'^\d+/\d+$')
IDENT = re.compile(r'^[A-Za-z_][A-Za-z0-9_]*\s*=')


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


def lhs_form(raw, clean, lhs):
    if not re.search(r'\d', lhs):
        return 'lhs_var' if IDENT.match(lhs.strip()) else 'lhs_empty'
    if raw.startswith('\\frac') or lhs.strip().startswith('('):
        return 'lhs_frac'
    if re.search(r'[A-Za-z]', lhs):
        return 'lhs_text'
    return 'lhs_plain'


def rhs_form(raw, clean, rhs):
    suffix = bool(re.search(r'[A-Za-z]', rhs))
    if '\\boxed' in raw:
        return 'rhs_boxed', suffix
    if not re.search(r'\d', rhs):
        return 'rhs_empty', suffix
    if '%' in rhs:
        return 'rhs_percent', suffix
    toks = [t for t in NUMSTR.findall(rhs) if t.strip()]
    if any(FRAC.match(t.replace(',', '')) for t in toks):
        return 'rhs_fraction', suffix
    if '$' in rhs:
        return 'rhs_dollar', suffix
    if suffix:
        return 'rhs_text', suffix
    return 'rhs_plain', False


def role_of(raw, line_no, in_code):
    if '\\boxed' in raw:
        return 'boxed'
    low = raw.lower()
    if 'answer is' in low or 'so the answer' in low or '####' in low:
        return 'answer_mark'
    if in_code:
        return 'code_var'
    if '=' in raw:
        return 'eq'
    if line_no == 1:
        return 'stem'
    return 'narr'


def val_form(v):
    if v is None:
        return 'rhs_empty'
    s = str(v)
    if FRAC.match(s):
        return 'rhs_fraction'
    try:
        f = float(s.replace(',', '').replace('$', ''))
        return 'rhs_plain' if f == int(f) else 'rhs_decimal'
    except ValueError:
        return 'rhs_text'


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
    status_lhs = {'chain_hit': {}, 'missed_eq': {}, 'code_var': {}, 'narr_plain': {}}
    status_rhs = {'chain_hit': {}, 'missed_eq': {}, 'code_var': {}, 'narr_plain': {}}

    for q in sorted(chains):
        text = chains[q]['text']
        a, b = v1[q], v2[q]
        mf = a.get('model_final')
        vp_lines = sorted(x['line'] for x in b['vp'])
        vp_value_by_line = {}
        for x in b['vp']:
            vp_value_by_line.setdefault(x['line'], []).append(x['value'])
        line_rows = []
        in_code = False
        for i, raw in enumerate(text.split('\n'), 1):
            if raw.strip().startswith('```'):
                in_code = not in_code
                clean = latex_clean(raw)
                line_rows.append({
                    'line': i, 'role': 'fence', 'status': 'narr_plain',
                    'lhs_form': None, 'rhs_form': None, 'suffix_unit': False,
                    'mf_hit': False, 'hits': [], 'raw': raw.strip()[:120],
                })
                continue
            clean = latex_clean(raw)
            nums = nums_in_line(raw)
            mf_hit = mf is not None and any(abs(n - mf) <= TOL for n in nums)
            has_eq = '=' in clean
            if i in vp_value_by_line:
                status = 'chain_hit'
            elif in_code:
                status = 'code_var'
            elif has_eq:
                status = 'missed_eq'
            else:
                status = 'narr_plain'

            if status == 'chain_hit':
                # 围栏命中行形态挂落盘 vp.value，不在整行上复刻 CHAIN 正则（PIT-1852/845 教训）
                lf, suf = None, False
                rf = val_form(vp_value_by_line.get(i, [None])[0])
            elif has_eq:
                lhs, rhs = clean.split('=', 1)
                lf = lhs_form(raw, clean, lhs.strip())
                rf, suf = rhs_form(raw, clean, rhs.strip())
            else:
                lf, rf, suf = None, None, False

            if lf:
                status_lhs[status][lf] = status_lhs[status].get(lf, 0) + 1
            if rf:
                status_rhs[status][rf] = status_rhs[status].get(rf, 0) + 1

            line_rows.append({
                'line': i,
                'role': role_of(raw, i, in_code),
                'status': status,
                'lhs_form': lf,
                'rhs_form': rf,
                'suffix_unit': suf,
                'mf_hit': mf_hit,
                'hits': vp_value_by_line.get(i, []),
                'raw': raw.strip()[:120],
            })
        rows.append({
            'qid': q,
            'label': a.get('label'),
            'v4_label': b.get('v4_label'),
            'gold_final': a.get('gold_final'),
            'mf': mf,
            'method': a.get('model_final_method'),
            'vp_lines': vp_lines,
            'mf_hit_lines': [lr['line'] for lr in line_rows if lr['mf_hit']],
            'lines': line_rows,
        })

    summary = {
        'questions': len(rows),
        'status_lhs_counter': status_lhs,
        'status_rhs_counter': status_rhs,
        'code_var_qids': [r['qid'] for r in rows if any(
            lr['status'] == 'code_var' for lr in r['lines'])],
    }
    json.dump({'summary': summary, 'rows': rows}, open(OUT_F, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
