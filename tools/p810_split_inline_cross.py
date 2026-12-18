# p810 行内多值与行间重复拆分本地静态试跑（接 809 PIT-1821，回应景华 1918b）
# 背景：809 把块按题内同值并成「处」，未拆处内部结构。1918b 指出两种重复不是一回事：
#   行间重复（同值落在不同行）可按值合并；行内多值（同一行并列多等式取到同值）
#   不是重复记，去重后报一处命中会偏低，要判的是「一行是否允许多值」。
# 本轮不写回采集脚本、不扩池、不重跑 300 样本；只在 808 三口径候选上做分类计数。
# 纯静态：不加载模型、不调云端 API。输入 808 读数 json（已含全量候选字段）。
import os, json

HERE = os.path.dirname(__file__)
SRC = os.path.join(HERE, '..', 'p808', 'p808_isolation_probe.json')

# 三口径过滤，复刻 808 scope：
#   P0 全留；P1 剔围栏内；P2 剔围栏且只留末值层（final_match）
def filter_cs(cands, caliber):
    out = []
    for x in cands:
        if caliber in ('P1', 'P2') and x['in_fence']:
            continue
        if caliber == 'P2' and not x['final_match']:
            continue
        out.append(x)
    return out


def classify(g):
    # g: 同 val 的一组候选
    lines = [x['line'] for x in g]
    n_line = len(set(lines))
    has_repeat_line = n_line < len(lines)
    if len(g) == 1:
        return 'single'
    if has_repeat_line and n_line == 1:
        return 'inline_only'
    if (not has_repeat_line) and n_line >= 2:
        return 'cross_only'
    return 'mixed'


def empty_cat():
    return {'blocks': 0, 'spots': 0, 'eq_model': 0, 'eq_gold': 0, 'final_match': 0}


def main():
    d = json.load(open(SRC))
    rows = d['rows']
    summary = d['summary']

    calibers = ['P0', 'P1', 'P2']
    bench = {'P0': summary['P0_all']['n'], 'P1': summary['P1_drop_fence']['n'],
             'P2': summary['P2_drop_fence_final_only']['n']}

    report = {'calibers': {}, 'inline_details': [], 'reconcile': []}

    for cal in calibers:
        cats = {k: empty_cat() for k in ['single', 'inline_only', 'cross_only', 'mixed']}
        total_blocks = 0
        total_spots = 0
        for r in rows:
            cs = filter_cs(r['candidates'], cal)
            groups = {}
            for x in cs:
                groups.setdefault(x['val'], []).append(x)
            for val, g in groups.items():
                cat = classify(g)
                c = cats[cat]
                c['blocks'] += len(g)
                c['spots'] += 1
                c['eq_model'] += sum(1 for x in g if x['eq_model'])
                c['eq_gold'] += sum(1 for x in g if x['eq_gold'])
                c['final_match'] += sum(1 for x in g if x['final_match'])
                total_blocks += len(g)
                total_spots += 1
                if cat in ('inline_only', 'mixed'):
                    report['inline_details'].append({
                        'qid': r['qid'], 'val': val, 'category': cat,
                        'lines': sorted({x['line'] for x in g}),
                        'block_count': len(g),
                        'eq_model': any(x['eq_model'] for x in g),
                        'eq_gold': any(x['eq_gold'] for x in g),
                        'final_match': any(x['final_match'] for x in g),
                        'left_texts': [x['left_text'] for x in g],
                        'caliber': cal,
                    })
        # 对账：总块数必须与 808 summary 一致
        report['reconcile'].append({'caliber': cal, 'bench': bench[cal], 'got': total_blocks,
                                    'match': total_blocks == bench[cal]})
        cats['_total'] = {'blocks': total_blocks, 'spots': total_spots}
        report['calibers'][cal] = cats

    # 落盘三要件自检：写出后再读回，断言非空、可解析、对账全绿
    dst = os.path.join(HERE, 'p810_split_inline_cross.json')
    with open(dst, 'w') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    back = json.load(open(dst))
    assert back and back['reconcile']
    for r in back['reconcile']:
        assert r['match'], r
    # 只保留三口径各一条 inline 明细（避免重复记账）
    seen = set()
    uniq = []
    for x in back['inline_details']:
        k = (x['qid'], x['val'], x['category'])
        if k in seen:
            continue
        seen.add(k)
        uniq.append(x)
    back['inline_details'] = uniq
    with open(dst, 'w') as f:
        json.dump(back, f, ensure_ascii=False, indent=2)

    print(json.dumps({'calibers': back['calibers'], 'reconcile': back['reconcile']},
                     ensure_ascii=False, indent=2))
    print('inline_details:')
    for x in back['inline_details']:
        print('  q%-2s val=%-8s %-13s lines=%s blocks=%s 左=%s' % (
            x['qid'], x['val'], x['category'], x['lines'], x['block_count'], x['left_texts']))


if __name__ == '__main__':
    main()
