# p807 缺口补规则本地静态试跑（接 806 三步自查）
# 背景：806 把零 vp 缺口分三类——回包损坏 / 规则覆盖缺口 / 金标锚洞。
# 本轮只在现有 20 题 v4 旧链正文上做两件试跑，不改采集脚本口径、不扩池、不重跑 300 样本：
#   A. prose 等式放宽规则：现有 CHAIN 只采「数字算式 运算符 数字 等于 数字」等式右侧；
#      放宽规则 P 取「等号右侧第一个数字」，左侧是文字也采。对比现有 chain 命中，
#      列新增候选行号/值、是否落在已采 vp 值集、是否在已命中题上造成重复候选（误伤）。
#   B. 分数形态分布扫描：扫 LaTeX 分式、美元分数、裸分数、代码围栏，
#      对照 gold/model 是否被尺子整数化误采。
#   C. 字段外部/自报分类：接景华 1916「构造性必然不等于判断把握」，
#      静态列现有特征哪些是外部从 logits 算、哪些是外部锚、哪些是文本内自我定位。
# 纯静态：不加载模型、不调云端 API。输入 p514_chains.jsonl 与两份 value_points.jsonl。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

D = r'\$?\d[\d,]*(?:\.\d+)?'
CHAIN = re.compile(r'(' + D + r'(?:\s*[+\-*/xX×÷]\s*' + D + r')+)\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)')
# 放宽规则 P：等号右侧第一个数字，左侧文字行也采
P_EQ = re.compile(r'=\s*\$?(\d[\d,]*(?:\.\d+)?)')
FRAC_DOLLAR = re.compile(r'\$\s*(\d+)\s*/\s*(\d+)\s*\$')
FRAC_PROSE = re.compile(r'(\d+)\s*/\s*(\d+)')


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


def to_float(tok):
    try:
        return float(tok.replace(',', ''))
    except ValueError:
        return None


def main():
    chains = [json.loads(l) for l in open(os.path.join(RG, 'p514_chains.jsonl')) if l.strip()]
    vp3 = [json.loads(l) for l in open(os.path.join(RG, 'p761_value_points.jsonl')) if l.strip()]
    vp4 = [json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl')) if l.strip()]

    rows = []
    for c, v3, v4 in zip(chains, vp3, vp4):
        qid = c['qid']
        text = c['text']
        raw_lines = text.split('\n')
        v4_values = {round(p['value'], 6) for p in v4['vp']}

        chain_hits = []   # (line, rhs)
        p_hits = []       # (line, rhs, left_text)
        for li, line in enumerate(raw_lines):
            clean = latex_clean(line)
            for m in CHAIN.finditer(clean):
                chain_hits.append({'line': li + 1, 'rhs': m.group(2)})
            for m in P_EQ.finditer(clean):
                left = clean[:m.start()].strip()
                p_hits.append({'line': li + 1, 'rhs': m.group(1), 'left_text': left[:40]})

        chain_lines = {h['line'] for h in chain_hits}
        # A. 新增候选：P 命中行 CHAIN 未命中
        new_candidates = []
        for h in p_hits:
            if h['line'] not in chain_lines:
                v = to_float(h['rhs'])
                in_vp = v is not None and round(v, 6) in v4_values
                hit_model = v is not None and v4['model_final'] is not None and round(v, 6) == round(v4['model_final'], 6)
                hit_gold = v is not None and v4['gold_final'] is not None and round(v, 6) == round(v4['gold_final'], 6)
                new_candidates.append({
                    'line': h['line'], 'rhs': h['rhs'], 'left_text': h['left_text'],
                    'in_v4_vp': in_vp, 'equals_model': hit_model, 'equals_gold': hit_gold,
                })
        # 误伤：CHAIN 已命中的题上，P 多出的候选（同题 chain_lines 非空）
        over_candidates = [h for h in p_hits if h['line'] not in chain_lines and len(chain_lines) > 0]

        # B. 分数形态扫描
        frac_latex = text.count('\\frac')
        frac_dollar = FRAC_DOLLAR.findall(text)
        in_code = False
        frac_prose = []
        for li, line in enumerate(raw_lines):
            if '```' in line:
                in_code = not in_code
                continue
            if in_code:
                continue
            for fm in FRAC_PROSE.finditer(line):
                frac_prose.append({'line': li + 1, 'frac': fm.group(0)})
        fences = text.count('```')
        method = str(v4['model_final_method'] or '')
        fraction_method = method.startswith('fraction')

        rows.append({
            'qid': qid,
            'n_vp_v4': v4['n_vp'],
            'model_final': v4['model_final'],
            'gold_final': v4['gold_final'],
            'method': method,
            'chain_hits': len(chain_hits),
            'p_hits': len(p_hits),
            'new_candidates': new_candidates,
            'over_candidates_in_chain_q': len(over_candidates),
            'fraction': {
                'latex_frac': frac_latex,
                'dollar_frac': [f"{a}/{b}" for a, b in frac_dollar],
                'prose_frac': frac_prose,
                'fences': fences,
                'fraction_method': fraction_method,
            },
        })

    # 汇总
    tot_new = sum(len(r['new_candidates']) for r in rows)
    tot_over = sum(r['over_candidates_in_chain_q'] for r in rows)
    new_hit_model = sum(1 for r in rows for n in r['new_candidates'] if n['equals_model'])
    new_hit_gold = sum(1 for r in rows for n in r['new_candidates'] if n['equals_gold'])
    frac_rows = [r['qid'] for r in rows if r['fraction']['fraction_method']]
    dollar_frac_rows = [r['qid'] for r in rows if r['fraction']['dollar_frac']]

    summary = {
        'total': len(rows),
        'chain_hits_total': sum(r['chain_hits'] for r in rows),
        'p_hits_total': sum(r['p_hits'] for r in rows),
        'new_candidates_total': tot_new,
        'new_equals_model': new_hit_model,
        'new_equals_gold': new_hit_gold,
        'over_candidates_total': tot_over,
        'fraction_method_rows': frac_rows,
        'dollar_frac_rows': dollar_frac_rows,
        'note': '试跑口径：放宽规则只在 20 题 v4 旧链正文静态试，不写回采集脚本；补后候选不改变现有标签；文本内定位属自我可复现，不证正确性。',
    }

    out = {'summary': summary, 'rows': rows}
    dst = os.path.join(os.path.dirname(__file__), 'p807_rule_probe.json')
    with open(dst, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in rows:
        if r['new_candidates'] or r['fraction']['fraction_method'] or r['fraction']['dollar_frac']:
            print('q%-2d chain=%d p=%d new=%d over=%d frac=%s method=%s' % (
                r['qid'], r['chain_hits'], r['p_hits'], len(r['new_candidates']),
                r['over_candidates_in_chain_q'], r['fraction']['dollar_frac'], r['method']))
            for n in r['new_candidates']:
                print('      新增 line%d rhs=%s 左=%s in_vp=%s eq_model=%s eq_gold=%s' % (
                    n['line'], n['rhs'], n['left_text'], n['in_v4_vp'], n['equals_model'], n['equals_gold']))


if __name__ == '__main__':
    main()
