# 813 轮：金标答案形态普查 + 不全/错/缺值拆分静态探针
# 口径：内生识别阶段只用题本 tail 与 vp 成员位置；对错归因外挂金标锚。
# 输入：gsm8k_test.jsonl（题本）、p761/p762_value_points.jsonl（落值点）
# 不花 API、不加载模型。
import json, re, sys, os

RG = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
sys.path.insert(0, RG)
from q508_fill2 import rows, steps, fnum

# ---- 复刻 q509_pool 的 pure 选择（锁步数 4-6、无乘/let/变量误判）----
MUL = re.compile(r'(?<=[\d)])\s*[xX]\s*\$?(?=(?:\d|\.\d|\())')
LET = re.compile(r'(?<![a-z])let\s+[A-Za-z](?![a-z])|if we let|substituting')
VAR = re.compile(r'\b\d+[a-zA-Z]\b(?!\w)|\b[a-zA-Z]\s*[+\-*/]\s*[\d(]')

def alg3(r):
    hit = 0
    for ln in steps(r['answer']):
        s = MUL.sub('*', ln)
        if re.search(r'(?<![a-z])[xX](?![a-z])', s) or LET.search(ln.lower()) or VAR.search(s):
            hit += 1
    return hit

pool = [r for r in rows if 4 <= len(steps(r['answer'])) <= 6]
pure = [r for r in pool if alg3(r) == 0]
assert len(pure) == 514, 'pure 池数漂移: %d' % len(pure)

def tail_shape(tail):
    t = tail.strip()
    if re.fullmatch(r'\s*-?\d+\s*/\s*-?\d+', t):
        return 'fraction'
    if re.search(r'\d\.\d', t):
        return 'decimal'
    if re.fullmatch(r'\s*-?[\d,]+\s*', t):
        return 'int'
    # 多个独立数值并列（逗号/and 分隔）
    nums = re.findall(r'-?[\d,]+(?:\.\d+)?', t)
    if len(nums) >= 2:
        return 'multi'
    return 'other'

def load(fn):
    out = {}
    for l in open(os.path.join(RG, fn)):
        d = json.loads(l)
        out[d['qid']] = d
    return out

v3 = load('p761_value_points.jsonl')
v4 = load('p762_value_points.jsonl')
assert len(v3) == 20 and len(v4) == 20

rows_out = []
for i in range(20):
    ans = pure[i]['answer']
    tail = ans.split('####')[-1].strip()
    shape = tail_shape(tail)
    gold = fnum(tail)
    rec = {'qid': i, 'tail': tail, 'shape': shape, 'gold_final': gold}
    for tag, blk in (('v3', v3), ('v4', v4)):
        d = blk[i]
        vals = [x['value'] for x in d['vp']]
        gold_in = any(abs(v - gold) < 1e-6 for v in vals) if gold is not None else False
        model = d['model_final']
        model_eq = (model is not None and gold is not None and abs(model - gold) < 1e-6)
        rec[tag] = {
            'label': d['label'], 'v4_label': d['v4_label'],
            'n_vp': d['n_vp'], 'gold_in_vp': gold_in,
            'model_final': model, 'model_eq_gold': model_eq,
        }
    # 末值错题拆分（以 v4 口径为准；UNJ 单列）
    v4r = rec['v4']
    v3r = rec['v3']
    if v4r['v4_label'] == 'OK':
        rec['v4']['fault_class'] = 'ok'
    elif v3r['label'] == 'UNJ' or v4r['v4_label'] == 'UNJ':
        rec['v4']['fault_class'] = 'unjudgeable_fraction'
    else:
        if not v4r['gold_in_vp']:
            rec['v4']['fault_class'] = 'gold_absent_from_pool'
        elif v4r['model_final'] is not None and not v4r['model_eq_gold']:
            rec['v4']['fault_class'] = 'wrong_value'
        else:
            rec['v4']['fault_class'] = 'other_bad'
    # 不全判定：金标 tail 多值但 vp 只采到部分成员（本样本预计为 0，只做静态标记）
    if shape == 'multi' and v4r['n_vp'] < 2:
        rec['v4']['fault_class'] = 'incomplete_partial'
    rec['gold_tail_full'] = ans
    rows_out.append(rec)

# 四格：末值对错 × gold_in_vp（v4）
grid = {'hit_present': 0, 'hit_absent': 0, 'bad_present': 0, 'bad_absent': 0}
fault = {'ok': 0, 'wrong_value': 0, 'gold_absent_from_pool': 0,
         'unjudgeable_fraction': 0, 'incomplete_partial': 0, 'other_bad': 0}
shapes = {}
for r in rows_out:
    shapes[r['shape']] = shapes.get(r['shape'], 0) + 1
    f = r['v4']['fault_class']
    fault[f] = fault.get(f, 0) + 1
    if r['v4']['model_eq_gold']:
        grid['hit_present' if r['v4']['gold_in_vp'] else 'hit_absent'] += 1
    else:
        grid['bad_present' if r['v4']['gold_in_vp'] else 'bad_absent'] += 1

summary = {
    'n_pool_pure': len(pure),
    'n_sample': len(rows_out),
    'shape_dist': shapes,
    'v4_fault_dist': fault,
    'v4_grid_hitXpresent': grid,
    'anchor_check': {'n_rows': len(rows_out), 'v3_n': len(v3), 'v4_n': len(v4)},
}

out_json = os.path.join('/home/user/Doubao/chats/38439031943973378/p813',
                        'p813_answer_shape_probe.json')
json.dump({'summary': summary, 'rows': rows_out}, open(out_json, 'w'),
          ensure_ascii=False, indent=1)

# 落盘三要件自检：写出再读回断言对账锚
chk = json.load(open(out_json))
assert chk['summary']['n_sample'] == 20
assert chk['summary']['anchor_check']['n_rows'] == 20
assert chk['summary']['anchor_check']['v3_n'] == 20 and chk['summary']['anchor_check']['v4_n'] == 20
print(json.dumps(summary, ensure_ascii=False, indent=1))
for r in rows_out:
    print(r['qid'], r['shape'], r['tail'], '| v4', r['v4']['fault_class'],
          'in', r['v4']['gold_in_vp'], 'model', r['v4']['model_final'])
