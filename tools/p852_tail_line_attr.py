# p852 行界吞掉后的 tail 行归属与条件放大核查（接 851 挂起项，纯本地静态）
# 问题：norm_final 先整链折叠 \s+，再 split('\n')，lines 只剩 1 行；
#   ①tail=nums[-1] 落在原始哪一行（末行/中间行）；
#   ②兜底条件 '=' in last / 'answer' in last 被放大到整链，对比原设计只看末行；
#   ③设计路径（先切行再清洗末行）与实际路径（先折叠再切）末值是否一致。
# 规避 PIT-1852：正则只抓宽松数字串，小数/分数解析留代码侧。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(RG, "p514_chains.jsonl")
P762 = os.path.join(RG, "p762_value_points.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p852_tail_line_attr.json")

NUMSTR = r"\d+"  # 只抓整数串，规避可选分组嵌套（PIT-1852）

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

def digits(s):
    return re.findall(NUMSTR, s)

# 载入
chains = {}
for l in open(CHAINS):
    l = l.strip()
    if l:
        r = json.loads(l)
        chains[r['qid']] = r['text']
rows = [json.loads(l) for l in open(P762) if l.strip()]
targets = [r['qid'] for r in rows if r['model_final_method'] == 'last-line']
vp_last = {r['qid']: (r['vp'][-1]['value'] if r['vp'] else None) for r in rows}
vp_empty = {r['qid']: (len(r['vp']) == 0) for r in rows}

result = []
for qid in sorted(targets):
    text = chains[qid]
    raw_lines = [x for x in text.split('\n') if x.strip()]
    n_raw = len(raw_lines)
    raw_last = raw_lines[-1] if raw_lines else ''
    # 原设计条件：只看原始末行
    last_eq = '=' in raw_last
    last_ans = 'answer' in raw_last.lower()
    # 实际放大条件：整链
    whole_eq = '=' in text
    whole_ans = 'answer' in text.lower()
    # 实际路径：先 norm_final 整链折叠
    t = norm_final(text)
    actual_lines = [x for x in t.split('\n') if x.strip()]
    last = actual_lines[-1] if actual_lines else ''
    nums_actual = digits(last)
    tail = nums_actual[-1] if nums_actual else None
    # 设计路径：先切行，再只清洗末行
    design_last = norm_final(raw_last)
    nums_design = digits(design_last)
    design_tail = nums_design[-1] if nums_design else None
    # 设计分支判定（复刻 model_final：末行条件 → last-line；否则 steps 非空 → last-rhs；否则 none）
    steps_last = vp_last[qid]
    if nums_design and (last_eq or last_ans):
        design_method, design_value = 'last-line', design_tail
    elif steps_last is not None:
        design_method, design_value = 'last-rhs', steps_last
    else:
        design_method, design_value = 'none', None
    # tail 数字在原始各行的归属（latex_clean 后逐行找串）
    tail_lines = []
    if tail is not None:
        for li, line in enumerate(raw_lines):
            cl = latex_clean(line)
            if tail in digits(cl):
                tail_lines.append(li + 1)
    # 归属判定：末行/中间行/无
    if tail is None:
        attr = 'no_digit'
    elif n_raw in tail_lines:
        attr = 'last_line'
    elif tail_lines:
        attr = 'middle_line'
    else:
        attr = 'not_found'
    # 围栏空但 last-line 兜底造值（steps 接不住、靠整链叙述句取数）
    fence_made = vp_empty[qid] and design_method == 'none' and tail is not None
    result.append(dict(
        qid=qid, n_raw_lines=n_raw,
        last_line_head=raw_last[:90],
        cond_last_eq=last_eq, cond_last_ans=last_ans,
        cond_whole_eq=whole_eq, cond_whole_ans=whole_ans,
        actual_n_lines=len(actual_lines),
        tail=tail, design_tail=design_tail,
        tail_lines=tail_lines, tail_attr=attr,
        design_method=design_method, design_value=design_value,
        steps_last=steps_last, vp_empty=vp_empty[qid], fence_made=fence_made,
        design_equal_actual=(str(design_value) == str(tail)),
        branch_diff=design_method != 'last-line',
        mf_落盘=[r['model_final'] for r in rows if r['qid'] == qid][0],
        gf=[r['gold_final'] for r in rows if r['qid'] == qid][0],
    ))

# 汇总
summary = dict(
    n_lastline=len(result),
    attr_counter={},
    cond_mismatch=[],
    design_actual_diff=[],
    branch_diff_qids=[],
    fence_made_qids=[],
)
for r in result:
    summary['attr_counter'][r['tail_attr']] = summary['attr_counter'].get(r['tail_attr'], 0) + 1
    if not (r['cond_last_eq'] or r['cond_last_ans']) and (r['cond_whole_eq'] or r['cond_whole_ans']):
        summary['cond_mismatch'].append(r['qid'])
    if r['design_tail'] != r['tail']:
        summary['design_actual_diff'].append(dict(qid=r['qid'], design=r['design_tail'], actual=r['tail']))
    if r['branch_diff']:
        summary['branch_diff_qids'].append(dict(qid=r['qid'], design=r['design_method'], actual='last-line', value=r['design_value']))
    if r['fence_made']:
        summary['fence_made_qids'].append(r['qid'])

out = dict(summary=summary, detail=result)
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
for r in result:
    print('q%d lines=%d attr=%s tail=%s design=%s/%s steps_last=%s fence_made=%s' % (
        r['qid'], r['n_raw_lines'], r['tail_attr'], r['tail'], r['design_method'], r['design_value'],
        r['steps_last'], r['fence_made']))
