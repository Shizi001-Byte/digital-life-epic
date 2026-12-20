#!/usr/bin/env python3
# p850_two_layer_attr.py
# 850 主线：BAD5道末值错双层归因静态台账。
# 第一层 抽取脱节：链内末值（落盘 vp 最后一条 value）与 model_final 是否接住。
# 第二层 链内算错：接住的前提下，链内末值与金标是否一致。
# 口径：chain_tail 直接读落盘 vp.value，不复刻围栏正则取整行（PIT-1862）；
#       正则只抓宽松数字串，解析放代码侧（PIT-1852）；n=20 只记台账不升格规则结论。
import json, os, re, sys

REP = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
OUT = '/home/user/Doubao/chats/38439031943973378/p850/p850_two_layer_attr.json'

sys.path.insert(0, REP)
import q509_pool as QP

NUMSTR = r'[\d,.-]+'
TOL = 1e-6

def load_jsonl(name):
    rows = {}
    with open(os.path.join(REP, name), encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows[r['qid']] = r
    return rows

chains = load_jsonl('p514_chains.jsonl')
vp762 = load_jsonl('p762_value_points.jsonl')

BAD_QIDS = [0, 2, 6, 11, 15]

def to_num(s):
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    t = str(s).strip().replace(',', '').replace('$', '').replace('%', '')
    if t in ('', 'None', 'none'):
        return None
    try:
        return float(t)
    except ValueError:
        return None

HASH_NUM = re.compile(r'####\s*([\d,.-]+)')

def gold_num_from(text):
    # 金标数值在解答串尾部 #### 之后；取不到再退整串
    m = HASH_NUM.search(str(text))
    if m:
        return to_num(m.group(1))
    return to_num(text)

per_q = {}
for q in BAD_QIDS:
    c = chains[q]
    v = vp762[q]
    gold = QP.pure[q]['answer']
    gold_num = gold_num_from(gold)
    mf = v.get('model_final')
    mf_num = to_num(mf)
    method = v.get('model_final_method')
    vps = v.get('vp') or []
    # 链内末值：落盘 vp 最后一条 value（仅 last-line 口径可比；marked 路径 vp 末值是中间量）
    chain_tail = None
    tail_line = None
    if vps:
        last = vps[-1]
        chain_tail = to_num(last.get('value'))
        tail_line = last.get('line')
    # 抽取层判定：分口径
    if method == 'marked':
        # marked 链内末值取自 boxed/answer，与 mf 同源；vp 末值只记参考，不判脱节
        extract_layer = 'marked_source'
        chain_inner = mf_num
    elif chain_tail is None:
        extract_layer = 'no_vp'
        chain_inner = None
    elif mf_num is None:
        extract_layer = 'mf_none'
        chain_inner = None
    elif abs(chain_tail - mf_num) <= TOL:
        extract_layer = 'extract_ok'
        chain_inner = chain_tail
    else:
        extract_layer = 'extract_gap'
        chain_inner = chain_tail
    # 链内层判定（链内末值与金标比）
    if chain_inner is not None and gold_num is not None:
        chain_layer = 'chain_ok' if abs(chain_inner - gold_num) <= TOL else 'chain_wrong'
    else:
        chain_layer = 'chain_unchecked'
    per_q['q%d' % q] = {
        'gold': gold,
        'gold_num': gold_num,
        'model_final': mf,
        'model_final_num': mf_num,
        'method': method,
        'chain_tail_vp': chain_tail,
        'chain_tail_line': tail_line,
        'chain_inner': chain_inner,
        'n_vp': len(vps),
        'first_err': c.get('first_err'),
        'n_bad': c.get('n_bad'),
        'extract_layer': extract_layer,
        'chain_layer': chain_layer,
    }

summary = {
    'extract_ok': [k for k, x in per_q.items() if x['extract_layer'] == 'extract_ok'],
    'extract_gap': [k for k, x in per_q.items() if x['extract_layer'] == 'extract_gap'],
    'marked_source': [k for k, x in per_q.items() if x['extract_layer'] == 'marked_source'],
    'no_vp': [k for k, x in per_q.items() if x['extract_layer'] == 'no_vp'],
    'chain_wrong': [k for k, x in per_q.items() if x['chain_layer'] == 'chain_wrong'],
    'chain_ok': [k for k, x in per_q.items() if x['chain_layer'] == 'chain_ok'],
    'chain_unchecked': [k for k, x in per_q.items() if x['chain_layer'] == 'chain_unchecked'],
}

result = {'bad_qids': BAD_QIDS, 'summary': summary, 'per_q': per_q}
with open(OUT, 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(json.dumps(summary, ensure_ascii=False, indent=2))
for k, x in per_q.items():
    print(k, 'gold=%s mf=%s tail=%s method=%s extract=%s chain=%s' % (
        x['gold'], x['model_final'], x['chain_tail_vp'], x['method'],
        x['extract_layer'], x['chain_layer']))
