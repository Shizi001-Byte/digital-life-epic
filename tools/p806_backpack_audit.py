# p806 采集回包三步自查（镜像景华 1914）
# 背景：1914 景华撤回残本说，两条依据全崩——空页抓取失败被记成空页、缺字标记被拔了针。
# 病根：把自己的抓取失败当成见证残缺。两个方向同一个病：把自己的缺当成对方的缺。
# 镜像到我侧 B 命题账本：层B 采集范围洞不能只标「两端零 vp」，要先验自己的采集回包。
# 三步（对应 1914 做法）：
#   步骤一 验回包：文本非空、能切段、末非空行存在、字符数足够；v3 正文未回存，回包不可验。
#   步骤二 剥标记：扫括号占位、代码围栏、LaTeX 容器，剥除后再数数字。
#   步骤三 判值有无：金标值、模型末值在剥标记后的文本里能不能找到，落在什么载体。
# 口径对照：CHAIN 正则只采「数字算式 数字 运算符 数字 等于 数字」等式右侧，
#   叙述句、分式、代码赋值、boxed 都不在覆盖范围内。
# 纯静态：不加载模型、不调云端 API。输入 p514_chains.jsonl 与两份 value_points.jsonl。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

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

def num_variants(x):
    # 把目标浮点展开成可在文本里查找的形态：裸值、带一位小数、千分位逗号
    if x is None:
        return []
    out = set()
    out.add(("%.10f" % x).rstrip('0').rstrip('.'))
    out.add(str(int(x)) if abs(x - int(x)) < 1e-9 else str(round(x, 4)))
    iv = int(round(x))
    out.add(format(iv, ','))
    out.add("%.1f" % x)
    return [v for v in out if v]

def find_value(text, target):
    # 返回 (found, carrier, hit_line_index)
    # carrier 判据：该行 CHAIN 能否命中算式等式；boxed；分数形态；围栏内；其余叙述句。
    if target is None:
        return False, 'none_target', None
    lines = text.split('\n')
    variants = num_variants(target)
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        for v in variants:
            if v and v in line:
                if '```' in text:
                    carrier = 'code_block'
                elif '\\boxed' in line:
                    carrier = 'boxed'
                elif CHAIN.search(latex_clean(line)):
                    carrier = 'eq'
                elif re.search(r'\d\s*/\s*\d', line) and '/' in str(target):
                    carrier = 'fraction'
                else:
                    carrier = 'prose'
                return True, carrier, i + 1
    return False, 'missing', None

def carrier_of_text(text):
    fences = text.count('```')
    paren = len(re.findall(r'\([^)]{1,6}\)', text))
    latex = len(re.findall(r'\\\[|\\\]|\\\(|\\\)', text))
    return paren, fences, latex

def main():
    chains = [json.loads(l) for l in open(os.path.join(RG, 'p514_chains.jsonl'))]
    vp3 = [json.loads(l) for l in open(os.path.join(RG, 'p761_value_points.jsonl'))]
    vp4 = [json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl'))]

    rows = []
    for c, v3, v4 in zip(chains, vp3, vp4):
        qid = c['qid']
        text = c['text']
        paren, fences, latex = carrier_of_text(text)
        # 步骤一 验回包
        stripped = text.strip()
        lines = [l for l in stripped.split('\n') if l.strip()]
        backpack_ok = len(stripped) >= 15 and len(lines) >= 1 and bool(lines)
        # CHAIN 复跑命中数（对账现有 n_vp）
        chain_hits = []
        for li, line in enumerate(text.split('\n')):
            for m in CHAIN.finditer(latex_clean(line)):
                chain_hits.append((li + 1, m.group(2)))
        model_found, model_carrier, model_line = find_value(text, v4['model_final'])
        gold_found, gold_carrier, gold_line = find_value(text, v4['gold_final'])
        # 缺口归类：先回包、再分数金标锚洞、再代码块、再规则覆盖缺口、最后正常/缺失
        if not backpack_ok:
            gap = 'backpack_bad'
        elif model_final_is_fraction(v4['model_final_method'], text):
            gap = 'fraction_anchor'
        elif fences > 0:
            gap = 'code_block'
        elif len(chain_hits) == 0 and model_found:
            gap = 'rule_coverage_' + model_carrier
        elif len(chain_hits) > 0:
            gap = 'normal'
        else:
            gap = 'value_missing'
        rows.append({
            'qid': qid,
            'backpack_ok': backpack_ok,
            'v3_text_saved': False,  # v3 重生成正文当时未回存，回包不可验
            'markers': {'paren_placeholder': paren, 'fences': fences, 'latex_containers': latex},
            'gold_final': v4['gold_final'],
            'model_final': v4['model_final'],
            'model_method': v4['model_final_method'],
            'model_found': model_found, 'model_carrier': model_carrier, 'model_line': model_line,
            'gold_found': gold_found, 'gold_carrier': gold_carrier, 'gold_line': gold_line,
            'n_vp_v3': v3['n_vp'], 'n_vp_v4': v4['n_vp'],
            'chain_replay_hits': len(chain_hits),
            'gap_type': gap,
        })

    summary = {
        'total': len(rows),
        'backpack_ok': sum(1 for r in rows if r['backpack_ok']),
        'backpack_bad': sum(1 for r in rows if not r['backpack_ok']),
        'model_found': sum(1 for r in rows if r['model_found']),
        'model_missing': sum(1 for r in rows if not r['model_found']),
        'gap_type': {},
        'v3_backpack_unverifiable': sum(1 for r in rows if not r['v3_text_saved']),
    }
    for r in rows:
        summary['gap_type'][r['gap_type']] = summary['gap_type'].get(r['gap_type'], 0) + 1

    out = {'summary': summary, 'rows': rows}
    dst = os.path.join(os.path.dirname(__file__), 'p806_backpack_audit.json')
    with open(dst, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in rows:
        print('q%-2d backpack=%s model_found=%s carrier=%s nvp=%d/%d chain=%d gap=%s' % (
            r['qid'], r['backpack_ok'], r['model_found'], r['model_carrier'],
            r['n_vp_v3'], r['n_vp_v4'], r['chain_replay_hits'], r['gap_type']))

def model_final_is_fraction(method, text):
    return bool(method and str(method).startswith('fraction'))

if __name__ == '__main__':
    main()
