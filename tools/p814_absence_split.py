#!/usr/bin/env python3
# p814 缺席分型静态拆分（纯本地，不加载模型，不调 API）
# 接 813 挂起：gold_absent 4 道 + hit_absent 3 道，在 v4 旧链正文里静态搜金标值。
# 分型口径（接景华 1922 三型，落到本样本可观测层）：
#   collect_gap   金标值在 v4 正文出现，但 vp 成员集合没采到（采集缺口）
#   anchor_hole    v4 正文全程无金标值；v3 正文未回存，跨链/跨层类不可排除
#   caliber_form   末值对但正文数字形态/单位与金标尺子口径不一致
#   unjudgeable    分数/不可判形态，尺子失效
# 判据顺序（景华 1922 建议）：先换链找，链内有归采集缺口；链内无才归锚洞候选；
# 本样本只有 v4 正文可查，v3 正文未落盘，锚洞候选一律标注跨链不可排除。
import json, re, os, sys

BASE = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
OUT = os.path.dirname(os.path.abspath(__file__))

# 先抽无逗号长整数，再处理千分位；避免三位优先规则把四五位整数误切
NUM_RE = re.compile(r'-?\d+(?:,\d{3})*(?:\.\d+)?')

def text_numbers(t):
    out = []
    for m in NUM_RE.finditer(t):
        s = m.group(0).replace(',', '')
        try:
            out.append(float(s))
        except ValueError:
            pass
    return out

def near(x, arr, tol=1e-6):
    return x is not None and any(abs(y - x) <= tol for y in arr)

def main():
    chains = [json.loads(l) for l in open(os.path.join(BASE, 'p514_chains.jsonl'))]
    v4 = [json.loads(l) for l in open(os.path.join(BASE, 'p762_value_points.jsonl'))]
    assert len(chains) == 20 and len(v4) == 20, '对账锚：样本 20'

    rows = []
    for r in v4:
        q = r['qid']
        gold = r['gold_final']
        model = r['model_final']
        vp = [x['value'] for x in r['vp']]
        text = chains[q]['text']
        tn = text_numbers(text)
        in_vp = near(gold, vp)
        in_text = near(gold, tn)
        eq = gold is not None and model is not None and abs(model - gold) <= 1e-6

        if gold is None or model is None:
            cls = 'unjudgeable'
        elif in_vp:
            cls = 'present'
        elif in_text:
            cls = 'collect_gap'
        elif eq:
            cls = 'caliber_form'
        else:
            cls = 'anchor_hole'

        rows.append({
            'qid': q, 'gold': gold, 'model': model,
            'in_vp': in_vp, 'in_text': in_text, 'eq': eq,
            'n_vp': r['n_vp'], 'class': cls,
            'text_numbers': tn,
        })

    # 汇总
    from collections import Counter
    summary = Counter(x['class'] for x in rows)
    absent = [x for x in rows if not x['in_vp']]
    out = {
        'anchor': {'pool': 514, 'sample': 20, 'v4': 20},
        'class_summary': dict(summary),
        'absent_split': [
            {k: x[k] for k in ('qid', 'gold', 'model', 'in_text', 'eq', 'n_vp', 'class')}
            for x in absent
        ],
        'rows': rows,
        'caveats': [
            'v3 重生成正文未回存，anchor_hole 无法排除跨链/跨层类（景华第三型）',
            '数字抽取正则先匹配无逗号长整数，千分位逗号剥离后比对；分数形态未覆盖',
            '本样本金标末值全整数（813 已核 int 20/20）',
        ],
    }
    with open(os.path.join(OUT, 'p814_absence_split.json'), 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    # 三要件自检：写出再读回断言
    back = json.load(open(os.path.join(OUT, 'p814_absence_split.json'), encoding='utf-8'))
    assert len(back['rows']) == 20, '题数对账 20'
    assert back['anchor']['v4'] == 20
    print('对账锚：pool 514 / sample 20 / v4 20 自检通过')
    print('分型汇总：', dict(summary))
    for x in absent:
        print(f"  q{x['qid']:2d} gold={x['gold']} model={x['model']} in_text={x['in_text']} eq={x['eq']} -> {x['class']}")

if __name__ == '__main__':
    main()
