# p853 末行无数字、最后含数字行落在中间行的情形核查（接 852 挂起项，纯本地静态）
# 852 只覆盖 6 道 last-line，且 tail 全落末行；本轮全量 20 道扫原始行，定位「最后一个含数字的行」位置：
#   A last_digit_at_last：末行含数字；
#   B last_digit_at_middle：末行无数字，最后含数字行在中间行；
#   C no_digit：整条链无数字。
# 对 last-line 六道对照设计路径（先切行再判末行条件）与实际路径（先整链折叠再切）；
# marked/fraction 十四道只记形态与方法，不判兜底分支。
# 规避 PIT-1852：正则只抓宽松整数串，小数/分数解析留代码侧。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(RG, "p514_chains.jsonl")
P762 = os.path.join(RG, "p762_value_points.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p853_last_digit_line.json")

NUMSTR = r"\d+"  # 只抓整数串，规避可选分组嵌套（PIT-1852）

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

def digits(s):
    return re.findall(NUMSTR, s)

# 载入
chains = {}
for l in open(CHAINS):
    l = l.strip()
    if l:
        r = json.loads(l)
        chains[r['qid']] = r['text']
rows = {r['qid']: r for r in (json.loads(l) for l in open(P762) if l.strip())}

result = []
for qid in sorted(rows):
    text = chains[qid]
    raw_lines = [x for x in text.split('\n') if x.strip()]
    n_raw = len(raw_lines)
    # 逐行找最后一个含数字的行（1-indexed）
    last_digit_line = None
    line_digits = []
    for li, line in enumerate(raw_lines):
        d = digits(latex_clean(line))
        line_digits.append(d)
        if d:
            last_digit_line = li + 1
    last_line_digits = digits(latex_clean(raw_lines[-1])) if raw_lines else []
    if last_digit_line is None:
        form = 'no_digit'
    elif last_digit_line == n_raw:
        form = 'last_digit_at_last'
    else:
        form = 'last_digit_at_middle'
    r = rows[qid]
    vp = r['vp']
    steps_last = vp[-1]['value'] if vp else None
    vp_empty = len(vp) == 0
    entry = dict(
        qid=qid,
        method=r['model_final_method'],
        mf=r['model_final'], gf=r['gold_final'], v4=r['v4_label'],
        n_raw_lines=n_raw,
        last_digit_line=last_digit_line,
        last_line_has_digit=bool(last_line_digits),
        form=form,
        vp_empty=vp_empty, steps_last=steps_last,
        last_line_head=(raw_lines[-1][:90] if raw_lines else ''),
        last_digit_head=(raw_lines[last_digit_line - 1][:90] if last_digit_line else ''),
    )
    # 仅对 last-line 六道做设计/实际路径对照
    if r['model_final_method'] == 'last-line':
        raw_last = raw_lines[-1] if raw_lines else ''
        last_eq = '=' in raw_last
        last_ans = 'answer' in raw_last.lower()
        design_last = norm_final(raw_last)
        design_digits = digits(design_last)
        design_tail = design_digits[-1] if design_digits else None
        if design_digits and (last_eq or last_ans):
            design_method, design_value = 'last-line', design_tail
        elif steps_last is not None:
            design_method, design_value = 'last-rhs', steps_last
        else:
            design_method, design_value = 'none', None
        # 实际路径：整链折叠
        t = norm_final(text)
        actual_digits = digits(t)
        actual_tail = actual_digits[-1] if actual_digits else None
        entry.update(
            cond_last_eq=last_eq, cond_last_ans=last_ans,
            design_method=design_method, design_value=design_value,
            actual_tail=actual_tail,
            design_equal_actual=(str(design_value) == str(actual_tail)),
            branch_diff=design_method != 'last-line',
            fence_made=vp_empty and design_method == 'none' and actual_tail is not None,
        )
    result.append(entry)

summary = dict(
    form_counter={},
    middle_qids=[],
    lastline_rows=[e for e in result if e['method'] == 'last-line'],
    middle_lastline=[],
)
for e in result:
    summary['form_counter'][e['form']] = summary['form_counter'].get(e['form'], 0) + 1
    if e['form'] == 'last_digit_at_middle':
        summary['middle_qids'].append(e['qid'])
        if e['method'] == 'last-line':
            summary['middle_lastline'].append(e['qid'])

json.dump({'summary': summary, 'rows': result}, open(OUT, 'w'), ensure_ascii=False, indent=2)

print('form_counter', summary['form_counter'])
print('middle_qids', summary['middle_qids'])
print('middle_lastline', summary['middle_lastline'])
for e in result:
    print(e['qid'], e['method'], e['form'], 'lastdigit_line', e['last_digit_line'],
          'n_lines', e['n_raw_lines'], 'mf', e['mf'], 'vp_empty', e['vp_empty'])
