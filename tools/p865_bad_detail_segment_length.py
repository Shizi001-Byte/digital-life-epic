# p865 静态对账 p514 bad_detail 逐段内层条数与 entry 结构（不加载模型，不花 API）
# 上游 p514_run.py 第 69-76 行：bads=[bad_of(s) for s in segs]；
#   bad_counts=[len(b) for b in bads]；bad_detail=[b for b in bads if b]（压缩只留非空段）；
#   n_bad=sum(len(b) for b in bads)。
# 864 已核：bd 段数=非零段数、n_bad=counts 求和、first_err 对齐。
# 本轮下一层：①逐段配对 counts[nz[j]] == len(bd[j])；②entry 结构 [算式串, 复算期望值]；
#   ③n_bad 双路径（counts 求和 / bd 内层求和）；④空段/结构异常收集。
# 只核字段忠实度与结构，不复算算式对错（四道被标假阳性根因已在 848 收口）。
# 规避 PIT-1852：不引入上游复杂可选分组正则，结构判定全代码侧。
import os, sys, json

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
HERE = os.path.dirname(os.path.abspath(__file__))

rows = []
for line in open(os.path.join(RG, 'p514_chains.jsonl')):
    if line.strip():
        rows.append(json.loads(line))


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


out = []
agg = dict(seg_pair_match=0, entry_struct_ok=0, n_bad_two_path=0,
           empty_bd_seg=0, struct_bad_entry=0, multi_bad_seg=0,
           entry_total=0, entries_with_eq=0)
anomalies = []

for r in rows:
    qid = r['qid']
    c = r['bad_counts']
    bd = r['bad_detail']
    nz = [i for i, x in enumerate(c) if x > 0]

    # ①逐段配对：非零段计数值 vs bd 对应内层条数
    seg_pair = []
    seg_pair_ok = (len(nz) == len(bd))
    for j, i in enumerate(nz):
        want = c[i]
        got = len(bd[j]) if j < len(bd) else None
        seg_pair.append(dict(nz_index=i, want=want, got=got, match=(want == got)))
        if got != want:
            seg_pair_ok = False
            anomalies.append(dict(qid=qid, kind='seg_count_mismatch',
                                  nz_index=i, want=want, got=got))

    # ②entry 结构核查
    struct_ok = True
    entry_struct_fail = []
    entry_count = 0
    with_eq = 0
    for j, seg in enumerate(bd):
        if len(seg) == 0:
            agg['empty_bd_seg'] += 1
            anomalies.append(dict(qid=qid, kind='empty_bd_seg', seg=j))
            struct_ok = False
            continue
        for e in seg:
            entry_count += 1
            fail = []
            if not isinstance(e, list):
                fail.append('not_list')
            else:
                if len(e) != 2:
                    fail.append('len_not_2:%d' % len(e))
                if len(e) >= 1 and not isinstance(e[0], str):
                    fail.append('first_not_str')
                if len(e) >= 2 and not is_num(e[1]):
                    fail.append('second_not_num:%r' % (type(e[1]).__name__))
                if len(e) >= 1 and isinstance(e[0], str) and '=' in e[0]:
                    with_eq += 1
                elif len(e) >= 1 and isinstance(e[0], str):
                    fail.append('no_eq_in_expr')
            if fail:
                struct_ok = False
                entry_struct_fail.append(dict(seg=j, entry=e, fail=fail))
                anomalies.append(dict(qid=qid, kind='entry_struct', seg=j, fail=fail))

    # ③n_bad 双路径
    counts_sum = sum(c)
    bd_sum = sum(len(seg) for seg in bd)
    n_bad_ok = (counts_sum == bd_sum == r['n_bad'])

    multi = [i for i, x in enumerate(c) if x > 1]
    agg['multi_bad_seg'] += len(multi)

    agg['seg_pair_match'] += int(seg_pair_ok)
    agg['entry_struct_ok'] += int(struct_ok)
    agg['n_bad_two_path'] += int(n_bad_ok)
    agg['entry_total'] += entry_count
    agg['entries_with_eq'] += with_eq
    agg['struct_bad_entry'] += len(entry_struct_fail)

    out.append(dict(
        qid=qid, n_steps=r['n_steps'], n_steps_line=r['n_steps_line'],
        nz_index=nz, seg_pair=seg_pair,
        seg_pair_ok=seg_pair_ok, struct_ok=struct_ok,
        struct_fail=entry_struct_fail, n_bad=r['n_bad'],
        counts_sum=counts_sum, bd_sum=bd_sum, n_bad_ok=n_bad_ok,
        entry_count=entry_count))

for o in out:
    print('q%2d n_st=%2d line=%2d nz=%s seg=%s struct=%s nbad=%s counts=%d bd=%d' % (
        o['qid'], o['n_steps'], o['n_steps_line'], o['nz_index'],
        o['seg_pair_ok'], o['struct_ok'], o['n_bad'], o['counts_sum'], o['bd_sum']))

print('\n=== 汇总 ===')
print('逐段条数配对一致: %d/20' % agg['seg_pair_match'])
print('entry 结构全绿:   %d/20' % agg['entry_struct_ok'])
print('n_bad 双路径一致: %d/20' % agg['n_bad_two_path'])
print('entry 总数: %d，含=算式: %d' % (agg['entry_total'], agg['entries_with_eq']))
print('空 bd 段: %d，结构异常条目: %d，单段多 bad 段: %d' % (
    agg['empty_bd_seg'], agg['struct_bad_entry'], agg['multi_bad_seg']))
print('异常清单: %s' % json.dumps(anomalies, ensure_ascii=False))

json.dump(dict(aggregate=agg, anomalies=anomalies, records=out),
          open(os.path.join(HERE, 'p865_bad_detail_segment_length.json'), 'w'),
          ensure_ascii=False, indent=1)
