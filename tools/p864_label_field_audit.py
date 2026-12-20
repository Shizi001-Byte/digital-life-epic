# p864 静态对账 p514 标注字段内部一致性（不加载模型，不花 API）
# 口径复刻上游 p514_run.py 第 69-76 行：segs 按 PUNCT 句段 ep 对齐；
#   first_err=首个非空 bad 段下标；bad_counts=各段 bad 算式数；ents 长度=ep；
#   bad_detail 压缩存储只留非空段（不可按下标对齐）；n_bad=counts 求和。
# 本轮只做字段层内部对账，不重判算式对错（四道被标假阳性根因已在 848 收口）。
# 规避 PIT-1852：不引入上游复杂可选分组正则，纯字段长度/下标对齐，代码侧判定。
import os, sys, json

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

rows = []
for line in open(os.path.join(RG, 'p514_chains.jsonl')):
    if line.strip():
        rows.append(json.loads(line))

out = []
agg = dict(counts_len_minus_nsteps={}, ents_len_minus_nsteps={},
           first_err_consistent=0, n_bad_consistent=0,
           bd_len_match=0, tail_segment_zero=0, multi_bad_seg=0)

for r in rows:
    qid = r['qid']
    n = r['n_steps']
    c = r['bad_counts']
    e = r['ents']
    bd = r['bad_detail']
    fe = r['first_err']

    nonzero = [i for i, x in enumerate(c) if x > 0]
    first = nonzero[0] if nonzero else None

    counts_len_diff = len(c) - n
    ents_len_diff = len(e) - n
    fe_consistent = (fe == first)
    n_bad_consistent = (sum(c) == r['n_bad'])
    bd_len_match = (len(bd) == len(nonzero))
    tail_zero = (c[-1] == 0) if c else True
    multi = [i for i, x in enumerate(c) if x > 1]

    agg['counts_len_minus_nsteps'][str(counts_len_diff)] = agg['counts_len_minus_nsteps'].get(str(counts_len_diff), 0) + 1
    agg['ents_len_minus_nsteps'][str(ents_len_diff)] = agg['ents_len_minus_nsteps'].get(str(ents_len_diff), 0) + 1
    agg['first_err_consistent'] += int(fe_consistent)
    agg['n_bad_consistent'] += int(n_bad_consistent)
    agg['bd_len_match'] += int(bd_len_match)
    agg['tail_segment_zero'] += int(tail_zero)
    agg['multi_bad_seg'] += len(multi)

    out.append(dict(
        qid=qid, n_steps=n, n_steps_line=r['n_steps_line'],
        counts_len=len(c), ents_len=len(e), bd_len=len(bd),
        first_err=fe, first_nonzero=first,
        nonzero_seg=nonzero, multi_bad_seg=multi,
        fe_consistent=fe_consistent, n_bad_consistent=n_bad_consistent,
        bd_len_match=bd_len_match, tail_zero=tail_zero,
        n_bad=r['n_bad'], counts_sum=sum(c),
        bd=bd,
        note='first_err 是 PUNCT 句段下标，不是换行步号(n_steps_line)，两套下标不可互引'
    ))

for o in out:
    print('q%2d n_st=%2d line=%2d counts=%d ents=%d bd=%d first=%s first_nz=%s fe=%s nbad=%s' % (
        o['qid'], o['n_steps'], o['n_steps_line'], o['counts_len'], o['ents_len'],
        o['bd_len'], o['first_err'], o['first_nonzero'],
        o['fe_consistent'], o['n_bad_consistent']))

print('\n=== 汇总 ===')
print('counts_len - n_steps:', agg['counts_len_minus_nsteps'])
print('ents_len  - n_steps:', agg['ents_len_minus_nsteps'])
print('first_err 一致: %d/20' % agg['first_err_consistent'])
print('n_bad 求和一致: %d/20' % agg['n_bad_consistent'])
print('bd 段数匹配: %d/20' % agg['bd_len_match'])
print('末尾余段全 0: %d/20' % agg['tail_segment_zero'])
print('单段多 bad 算式数:', agg['multi_bad_seg'])

json.dump(dict(aggregate=agg, records=out),
          open(os.path.join(os.path.dirname(__file__), 'p864_label_field_audit.json'), 'w'),
          ensure_ascii=False, indent=1)
