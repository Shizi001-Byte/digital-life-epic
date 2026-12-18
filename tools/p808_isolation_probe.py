# p808 隔离层与末值归属分层本地静态试跑（接 807 PIT-1819）
# 背景：807 放宽等号规则 P 试跑，16 新增候选里混入中间值与代码围栏内变量初值。
# 本轮不写回采集脚本口径、不扩池、不重跑 300 样本，补后候选不改变现有标签：
#   1. 围栏隔离层：按三反引号分段，围栏内行不采（代码变量初值、代码赋值行剔除）。
#   2. 末值归属分层：候选先按「是否等于模型末值 / 金标末值」分 final_match 与
#      intermediate；中间步骤等式、分项等式归 intermediate，不单列末值。
#   3. 三口径对账：P0 全采（复刻 807 P） / P1 剔围栏 / P2 剔围栏且只留末值层。
# 纯静态：不加载模型、不调云端 API。输入 p514_chains.jsonl 与两份 value_points.jsonl。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

D = r'\$?\d[\d,]*(?:\.\d+)?'
CHAIN = re.compile(r'(' + D + r'(?:\s*[+\-*/xX×÷]\s*' + D + r')+)\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)')
P_EQ = re.compile(r'=\s*\$?(\d[\d,]*(?:\.\d+)?)')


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


def load_lines(text):
    # 围栏标记：切刀行（含三反引号）本身不计围栏内；返回每行 (原文, 是否围栏内)
    raw = text.split('\n')
    in_code = False
    flags = []
    for line in raw:
        if '```' in line:
            flags.append(False)
            in_code = not in_code
            continue
        flags.append(in_code)
    return raw, flags


def main():
    chains = [json.loads(l) for l in open(os.path.join(RG, 'p514_chains.jsonl')) if l.strip()]
    vp3 = [json.loads(l) for l in open(os.path.join(RG, 'p761_value_points.jsonl')) if l.strip()]
    vp4 = [json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl')) if l.strip()]

    rows = []
    for c, v3, v4 in zip(chains, vp3, vp4):
        qid = c['qid']
        raw, flags = load_lines(c['text'])
        model_final = v4['model_final']
        gold_final = v4['gold_final']
        v4_values = {round(p['value'], 6) for p in v4['vp']}

        # 最后一个非空行号（1-indexed）
        last_nonempty = 0
        for li, line in enumerate(raw, 1):
            if line.strip():
                last_nonempty = li

        chain_lines = set()
        cands = []
        for li, line in enumerate(raw, 1):
            clean = latex_clean(line)
            for m in CHAIN.finditer(clean):
                chain_lines.add(li)
            for m in P_EQ.finditer(clean):
                val = to_float(m.group(1))
                eq_model = val is not None and model_final is not None and round(val, 6) == round(model_final, 6)
                eq_gold = val is not None and gold_final is not None and round(val, 6) == round(gold_final, 6)
                final_match = eq_model or eq_gold
                cands.append({
                    'line': li, 'rhs': m.group(1), 'val': val,
                    'in_fence': flags[li - 1],
                    'is_last_line': li == last_nonempty,
                    'eq_model': eq_model, 'eq_gold': eq_gold,
                    'final_match': final_match,
                    'in_v4_vp': val is not None and round(val, 6) in v4_values,
                    'left_text': clean[:m.start()].strip()[:40],
                })

        def scope(p0=False, drop_fence=False, final_only=False):
            out = []
            for x in cands:
                if not p0 and drop_fence and x['in_fence']:
                    continue
                if not p0 and final_only and not x['final_match']:
                    continue
                out.append(x)
            return out

        p0 = scope(p0=True)
        p1 = scope(drop_fence=True)
        p2 = scope(drop_fence=True, final_only=True)

        def stat(cs):
            return {
                'n': len(cs),
                'eq_model': sum(1 for x in cs if x['eq_model']),
                'eq_gold': sum(1 for x in cs if x['eq_gold']),
                'final_match': sum(1 for x in cs if x['final_match']),
                'intermediate': sum(1 for x in cs if not x['final_match']),
                'fence_removed': sum(1 for x in cands if x['in_fence']),
            }

        rows.append({
            'qid': qid,
            'n_vp_v4': v4['n_vp'],
            'model_final': model_final,
            'gold_final': gold_final,
            'method': str(v4['model_final_method'] or ''),
            'chain_lines': sorted(chain_lines),
            'candidates': cands,
            'P0': stat(p0),
            'P1': stat(p1),
            'P2': stat(p2),
        })

    def agg(key):
        return {k: sum(r[key][k] for r in rows) for k in ['n', 'eq_model', 'eq_gold', 'final_match', 'intermediate']}

    summary = {
        'total': len(rows),
        'P0_all': agg('P0'),
        'P1_drop_fence': agg('P1'),
        'P2_drop_fence_final_only': agg('P2'),
        'fence_removed_total': sum(r['P0']['fence_removed'] for r in rows),
        'note': '三口径：P0 复刻 807 放宽规则；P1 剔围栏内候选；P2 剔围栏且只留末值层。final_match=等于模型末值或金标末值；其余归 intermediate。试跑口径，不写回采集脚本，不改变现有标签。',
    }

    out = {'summary': summary, 'rows': rows}
    dst = os.path.join(os.path.dirname(__file__), 'p808_isolation_probe.json')
    with open(dst, 'w') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    for r in rows:
        if r['candidates'] and (r['P0']['fence_removed'] or r['qid'] in (8, 11)):
            print('q%-2d chain_lines=%s model=%s gold=%s' % (r['qid'], r['chain_lines'], r['model_final'], r['gold_final']))
            for x in r['candidates']:
                print('      L%-2d rhs=%s fence=%s last=%s final=%s eqM=%s eqG=%s in_vp=%s 左=%s' % (
                    x['line'], x['rhs'], x['in_fence'], x['is_last_line'], x['final_match'],
                    x['eq_model'], x['eq_gold'], x['in_v4_vp'], x['left_text']))


if __name__ == '__main__':
    main()
