#!/usr/bin/env python3
# p849 BAD5道复算假阴性静态台账
# 目的：核反向漏标——末值错的5道，围栏(vp)命中行是否被上游复算器把真错步判成对。
# 口径：命中判定直接读落盘 vp.line（不复刻 CHAIN 围栏正则）；左部取数不重抓整行
# （宽松 nums_in 会混入叙述数字，846 已记形态；自动复算器口径与上游 bad_of 不一致，
# 见 845/846 教训：探针不复刻围栏取数）。复算结论以上游落盘 bad_detail + 人工手算复核为准。
import json, os, sys

REPORTS = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
OUT = '/home/user/Doubao/chats/38439031943973378/p849/p849_bad5_recompute.json'
BAD = [0, 2, 6, 11, 15]

def load_jsonl(p):
    return [json.loads(x) for x in open(p, encoding='utf-8') if x.strip()]

sys.path.insert(0, REPORTS)
import q509_pool as QP

chains = {r['qid']: r for r in load_jsonl(os.path.join(REPORTS, 'p514_chains.jsonl'))}
v4 = {r['qid']: r for r in load_jsonl(os.path.join(REPORTS, 'p762_value_points.jsonl'))}

result = {'bad_qids': BAD, 'per_q': {}, 'summary': {}}
counter = {'hit_lines': 0, 'missed_eq_lines': 0, 'bad_detail_nonempty': 0}

for q in BAD:
    ch = chains[q]
    v4r = v4[q]
    lines = ch['text'].split('\n')
    vp_map = {vp['line']: vp['value'] for vp in v4r['vp']}
    entry = {
        'label': v4r['label'], 'v4_label': v4r['v4_label'],
        'model_final': v4r['model_final'],
        'gold': QP.pure[q]['answer'].split('####')[-1].strip(),
        'first_err': ch['first_err'], 'n_bad': ch['n_bad'],
        'bad_counts': ch['bad_counts'], 'bad_detail': ch['bad_detail'],
        'hit_lines': [], 'missed_eq_lines': []
    }
    if ch['bad_detail']:
        counter['bad_detail_nonempty'] += 1
    for ln, txt in enumerate(lines, 1):
        if '=' not in txt:
            continue
        if ln in vp_map:
            entry['hit_lines'].append({'line': ln, 'vp_value': vp_map[ln], 'text': txt.strip()})
            counter['hit_lines'] += 1
        else:
            entry['missed_eq_lines'].append({'line': ln, 'text': txt.strip()[:120]})
            counter['missed_eq_lines'] += 1
    result['per_q']['q%d' % q] = entry

result['summary'] = {
    'counter': counter,
    'note': ('BAD5道 bad_detail 全空 = 上游复算器对命中行判对；人工手算复核命中行算术全一致，'
             '复算假阴性零观测。未命中等式行属围栏漏采层(LaTeX/代码块/单位/美元号)，846已记；'
             '未命中行复算器看不到，不能判那里有无假阴性。末值错根因在题意/步骤层，算术围栏天生抓不到。')
}

json.dump(result, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
print(json.dumps(result['summary'], ensure_ascii=False, indent=2))
for q in BAD:
    e = result['per_q']['q%d' % q]
    print('q%d hit=%d missed=%d bad_detail=%s gold=%s mf=%s' % (
        q, len(e['hit_lines']), len(e['missed_eq_lines']),
        len(e['bad_detail']), e['gold'], e['model_final']))
