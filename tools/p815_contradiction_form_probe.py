#!/usr/bin/env python3
# p815 同题内读数竞争形态静态探针（纯本地，不加载模型，不调 API）
# 接景华 1923 双向性检测思路：不判错值是什么机制，先记两侧有没有自相矛盾的形态。
# 数值域对应物：同一题正文内，末段结论步除末值外是否还并存另一个结果值。
# 纪律（无量锚，不升格）：
#   本样本没有分步量锚，不知道哪两个数对应同一个量；
#   因此只记形态候选，不判矛盾，不归因；候选是否同量待分词器/量锚复核。
# 输入：p514_chains.jsonl（v4 旧链正文）+ p762_value_points.jsonl（v4 落值点）
import json, re, os

BASE = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
OUT = os.path.dirname(os.path.abspath(__file__))

# 与 p814 同口径：先匹配无逗号长整数，千分位逗号剥离后比对；分数形态未覆盖
NUM_RE = re.compile(r'-?\d+(?:,\d{3})*(?:\.\d+)?')

def tnum(t):
    out = []
    for m in NUM_RE.finditer(t):
        s = m.group(0).replace(',', '')
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out

def right_side_numbers(line):
    # 按最后一个等号切右侧；等式右侧抽出的数值，最右一个记为该行结果值
    parts = line.split('=')
    if len(parts) <= 1:
        return [], None
    right = parts[-1]
    nums = tnum(right)
    return nums, (nums[-1] if nums else None)

def near(x, arr, tol=1e-6):
    return x is not None and any(abs(y - x) <= tol for y in arr)

def main():
    chains = [json.loads(l) for l in open(os.path.join(BASE, 'p514_chains.jsonl'))]
    v4 = [json.loads(l) for l in open(os.path.join(BASE, 'p762_value_points.jsonl'))]
    assert len(chains) == 20 and len(v4) == 20, '对账锚：样本 20 / v4 20'

    rows = []
    for c, r in zip(chains, v4):
        q = c['qid']
        gold = r['gold_final']
        model = r['model_final']
        lines = [ln for ln in c['text'].split('\n')]
        per_line = []
        result_seq = []
        for ln in lines:
            alln = tnum(ln)
            right_n, res = right_side_numbers(ln)
            per_line.append({'line': ln[:120], 'all': sorted(set(alln)),
                             'right': right_n, 'result': res})
            if res is not None:
                result_seq.append(res)
        alln = tnum(c['text'])
        # 末段竞争候选：最后三行结果值集合，扣除末值与金标末值
        tail_res = [x['result'] for x in per_line[-3:] if x['result'] is not None]
        cand = [v for v in sorted(set(tail_res))
                if not near(v, [model]) and not near(v, [gold])]
        tail_frag = [x['line'] for x in per_line[-3:]]
        rows.append({
            'qid': q, 'gold': gold, 'model': model,
            'n_lines': len(lines),
            'n_num': len(alln), 'n_uniq': len(set(alln)),
            'repeat_extra': len(alln) - len(set(alln)),
            'multi_value_lines': sum(1 for x in per_line if len(x['all']) >= 2),
            'result_seq': result_seq,
            'tail_candidates': cand,
            'tail_frag': tail_frag,
            'eq': gold is not None and model is not None and abs(model - gold) <= 1e-6,
        })

    # 末值对错分组对照（只描述分布，不做因果）
    ok = [x for x in rows if x['eq']]
    bad = [x for x in rows if not x['eq']]
    summary = {
        'sample': 20,
        'ok_n': len(ok), 'bad_n': len(bad),
        'ok_tail_cand_total': sum(len(x['tail_candidates']) for x in ok),
        'bad_tail_cand_total': sum(len(x['tail_candidates']) for x in bad),
        'multi_value_lines_total': sum(x['multi_value_lines'] for x in rows),
        'repeat_extra_total': sum(x['repeat_extra'] for x in rows),
    }

    out = {
        'anchor': {'pool': 514, 'sample': 20, 'v4': 20},
        'summary': summary,
        'rows': rows,
        'caveats': [
            '无量锚：候选是否对应同一量，待分步量锚或分词器复核；本轮不判矛盾、不归因',
            '行内多值是等式正常形态（左量右量加结果），作为分母记录，不作摇摆证据',
            '分数形态、单位、百分号未纳入结果值判定；末值标签以末值尺 v5 已核 15/20 为准',
            'v3 重生成正文未回存，跨链对照不可做',
        ],
    }
    with open(os.path.join(OUT, 'p815_contradiction_form.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # 三要件自检：写出再读回断言
    back = json.load(open(os.path.join(OUT, 'p815_contradiction_form.json'), encoding='utf-8'))
    assert len(back['rows']) == 20, '题数对账 20'
    assert back['anchor']['v4'] == 20
    print('对账锚：pool 514 / sample 20 / v4 20 自检通过')
    print('汇总：', summary)
    for x in rows:
        print(f"  q{x['qid']:2d} eq={x['eq']} multi={x['multi_value_lines']} repeat_extra={x['repeat_extra']} tail_cand={x['tail_candidates']}")

if __name__ == '__main__':
    main()
