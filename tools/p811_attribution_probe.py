# p811 重复块归属拆分与首块偏置本地静态试跑（接 810 PIT-1822，应景华 1919 回两条建议）
# 背景：810 把重复拆成行内多值与行间重复两类。本轮接景华 1919 回：
#   A. 行间重复块要再分归属档：几块等于金标末值、几块等于模型末值（非 gold）、几块是段内中间值。
#      等于末值的去重天经地义；混进中间值的不能与重复同锅，须单列过程值。
#   B. 行内多值去重存在第三个方向偏差：若按首次出现保留，可能系统性留下过程值、丢掉答案值，
#      结果是数量对了、位置错了（算错位）。本轮记录 inline 组各块出现序号与左右文，
#      试算首块保留与末块保留分别留下什么，不强行下结论归属。
# 口径：纯静态，不加载模型、不调云端 API。输入 p808_isolation_probe.json（808 已含三口径过滤与全量候选）。
# 三口径沿用 808：P0 全留；P1 剔 in_fence；P2 剔围栏且只留 final_match。
# 块归属三档：gold_hit（eq_gold）、model_only（eq_model 且非 eq_gold）、intermediate（两者都否）。
import json, os
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, '..', 'p808', 'p808_isolation_probe.json')
OUT = os.path.join(BASE, 'p811_attribution_probe.json')


def keep(x, caliber):
    if caliber == 'P0':
        return True
    if caliber == 'P1':
        return not x['in_fence']
    if caliber == 'P2':
        return (not x['in_fence']) and x['final_match']
    raise ValueError(caliber)


def tier(x):
    if x['eq_gold']:
        return 'gold_hit'
    if x['eq_model']:
        return 'model_only'
    return 'intermediate'


def classify(blocks):
    # blocks: list of (seq, cand)；同 val 组内
    lines = {b['line'] for _, b in blocks}
    line_counts = defaultdict(int)
    for _, b in blocks:
        line_counts[b['line']] += 1
    has_inline = any(c >= 2 for c in line_counts.values())
    has_cross = len(lines) >= 2
    if has_inline and has_cross:
        return 'mixed'
    if has_inline:
        return 'inline_only'
    if has_cross:
        return 'cross_only'
    return 'single'


def main():
    src = json.load(open(SRC))
    rows = src['rows']
    calibers = ['P0', 'P1', 'P2']
    result = {'calibers': {}, 'inline_details': [], 'cross_details': [], 'reconcile': []}

    bench = {'P0': 90, 'P1': 87, 'P2': 22}
    cross_bench = {'P0': 8, 'P1': 8, 'P2': 4}

    for caliber in calibers:
        total_blocks = 0
        cat_count = defaultdict(lambda: {'blocks': 0, 'spots': 0})
        cross_tier = defaultdict(int)
        cross_spots = defaultdict(set)

        for r in rows:
            cands = [(i, x) for i, x in enumerate(r['candidates']) if keep(x, caliber)]
            groups = defaultdict(list)
            for seq, x in cands:
                groups[round(x['val'], 6)].append((seq, x))
            for val, items in groups.items():
                cat = classify(items)
                total_blocks += len(items)
                cat_count[cat]['blocks'] += len(items)
                cat_count[cat]['spots'] += 1
                if cat == 'cross_only':
                    for seq, x in items:
                        cross_tier[tier(x)] += 1
                        cross_spots[tier(x)].add((r['qid'], val))
                    result['cross_details'].append({
                        'qid': r['qid'], 'val': val, 'category': cat,
                        'caliber': caliber, 'model_final': r['model_final'],
                        'gold_final': r['gold_final'],
                        'blocks': [{'seq': seq, 'line': x['line'], 'tier': tier(x),
                                    'eq_model': x['eq_model'], 'eq_gold': x['eq_gold'],
                                    'final_match': x['final_match'],
                                    'left_text': x['left_text']} for seq, x in items],
                    })

        result['calibers'][caliber] = {
            'total_blocks': total_blocks,
            'categories': {k: v for k, v in cat_count.items()},
            'cross_tier': dict(cross_tier),
            'cross_spots': {k: sorted(list(v)) for k, v in cross_spots.items()},
        }
        result['reconcile'].append({
            'caliber': caliber, 'bench_total': bench[caliber], 'got_total': total_blocks,
            'total_match': bench[caliber] == total_blocks,
            'bench_cross': cross_bench[caliber], 'got_cross': sum(cross_tier.values()),
            'cross_match': cross_bench[caliber] == sum(cross_tier.values()),
        })

    # B. inline 首块偏置：逐组记录序号、左右文、首块/末块保留各命中什么
    for r in rows:
        cands = [(i, x) for i, x in enumerate(r['candidates'])]
        groups = defaultdict(list)
        for seq, x in cands:
            groups[round(x['val'], 6)].append((seq, x))
        for val, items in groups.items():
            if classify(items) != 'inline_only':
                continue
            first = items[0][1]
            last = items[-1][1]
            result['inline_details'].append({
                'qid': r['qid'], 'val': val, 'category': 'inline_only',
                'block_count': len(items),
                'blocks': [{'seq': seq, 'line': x['line'],
                            'eq_model': x['eq_model'], 'eq_gold': x['eq_gold'],
                            'final_match': x['final_match'], 'left_text': x['left_text']}
                           for seq, x in items],
                'keep_first': {'eq_model': first['eq_model'], 'eq_gold': first['eq_gold'],
                               'final_match': first['final_match'], 'left_text': first['left_text']},
                'keep_last': {'eq_model': last['eq_model'], 'eq_gold': last['eq_gold'],
                              'final_match': last['final_match'], 'left_text': last['left_text']},
            })

    with open(OUT, 'w') as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    # 落盘三要件自检：写出再读回，断言非空、可解析、对账全绿
    check = json.load(open(OUT))
    assert check['reconcile'], '对账为空'
    for rec in check['reconcile']:
        assert rec['total_match'], rec
        assert rec['cross_match'], rec
    print('OK', json.dumps({'reconcile': check['reconcile']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
