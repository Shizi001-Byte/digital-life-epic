# p840_gold_trace.py
# 840 轮：金标 gold_final 题本溯源（对称补全 839 model 侧溯源）+ 双端末值形态配对台账。
# 纯本地静态，不调 API、不加载模型。正则只用宽松数字串字符类，解析放代码侧（PIT-1852 规避）。
import json, os, re, sys

REPORTS = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
sys.path.insert(0, REPORTS)
from q509_pool import pure  # q509_pool 依赖 q508_fill2

NUMSTR = re.compile(r'[\d,./-]+')  # 宽松数字串，数值解析在代码侧

def fnum(x):
    x = str(x).replace(',', '').replace('$', '').replace('%', '').strip()
    try:
        return float(x)
    except Exception:
        return None

def gold_shape(tail):
    t = tail.strip()
    if '/' in t:
        return 'fraction'
    if '%' in t:
        return 'percent'
    if '.' in t:
        return 'decimal'
    if re.fullmatch(r'[\d,]+', t):
        return 'int'
    return 'nonnumeric'

def model_shape(lastline, mf, method):
    if method and method.startswith('fraction'):
        return 'fraction_none'
    if 'boxed' in lastline:
        return 'boxed'
    if '%' in lastline:
        return 'percent_wrap'
    if isinstance(mf, (int, float)):
        return 'numeric'
    return 'narrative'

def shape_pair(gold, model):
    if gold == 'int' and model == 'numeric':
        return 'same_int'
    if model == 'percent_wrap':
        return 'percent_wrap'
    if model == 'fraction_none':
        return 'shape_mismatch'
    if model == 'boxed':
        return 'boxed_wrap'
    if gold == model:
        return 'same_shape'
    return 'shape_diff'

def raw_semantic(answer):
    # 仅粗扫末行符号，不可靠：除法算式 '/'、过程百分号都会误伤；答案语义须人工回句确认。
    last = [x.strip() for x in answer.split('\n') if x.strip() and not x.strip().startswith('####')]
    tail = last[-1] if last else ''
    if '%' in tail:
        return 'percent'
    if '/' in tail:
        return 'fraction'
    return 'plain'

p761 = {r['qid']: r for r in (json.loads(l) for l in open(os.path.join(REPORTS, 'p761_value_points.jsonl')))}
p514 = {r['qid']: r for r in (json.loads(l) for l in open(os.path.join(REPORTS, 'p514_chains.jsonl')))}

rows = []
for k in range(20):
    r = p761[k]
    c = p514[k]
    row = pure[k]
    tail = row['answer'].split('####')[-1].strip()
    g = fnum(tail)
    gold_match = g is not None and abs(g - r['gold_final']) < 1e-6
    lines = [x for x in c['text'].split('\n') if x.strip()]
    lastline = lines[-1].strip() if lines else ''
    mshape = model_shape(lastline, r['model_final'], r['model_final_method'])
    rows.append({
        'qid': k,
        'gold_tail': tail,
        'gold_shape': gold_shape(tail),
        'raw_semantic': raw_semantic(row['answer']),
        'gold_fnum': g,
        'disk_gold': r['gold_final'],
        'gold_match': gold_match,
        'model_final': r['model_final'],
        'model_method': r['model_final_method'],
        'model_shape': mshape,
        'shape_pair': shape_pair(gold_shape(tail), mshape),
        'label': r['label'],
        'v4_label': r['v4_label'],
        'lastline': lastline[:100],
    })

summary = {
    'n': len(rows),
    'gold_match_true': sum(1 for x in rows if x['gold_match']),
    'gold_match_false': [x['qid'] for x in rows if not x['gold_match']],
    'gold_shape_counter': {},
    'raw_semantic_counter': {},
    'model_shape_counter': {},
    'shape_pair_counter': {},
}
for x in rows:
    summary['gold_shape_counter'][x['gold_shape']] = summary['gold_shape_counter'].get(x['gold_shape'], 0) + 1
    summary['raw_semantic_counter'][x['raw_semantic']] = summary['raw_semantic_counter'].get(x['raw_semantic'], 0) + 1
    summary['model_shape_counter'][x['model_shape']] = summary['model_shape_counter'].get(x['model_shape'], 0) + 1
    summary['shape_pair_counter'][x['shape_pair']] = summary['shape_pair_counter'].get(x['shape_pair'], 0) + 1

out = {'summary': summary, 'rows': rows}
dst = '/home/user/Doubao/chats/38439031943973378/p840/p840_gold_trace.json'
with open(dst, 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(json.dumps(summary, ensure_ascii=False, indent=2))
for x in rows:
    print(f"q{x['qid']:2d} gold={x['gold_shape']:10} {x['gold_tail']:8} match={x['gold_match']} model={x['model_shape']:14} pair={x['shape_pair']:14} {x['label']}/{x['v4_label']}")
