# p866 静态对账 p514 bad_detail entry 内部三值（不加载模型，不花 API）
# 上游 p514_run.py 第 43-52 行 bad_of：
#   EQ 二元正则 (NUM) op (NUM) = (NUM)；x=g1, op=g2(xX->*), y=g3, z=g4；
#   v=eval(x op y)；阈值 abs(v-z)>1e-6+1e-6*abs(z)；不符追加 [m.group(0), round(v,4)]。
# 865 只核了 entry[1] 类型是数值、entry 结构齐全；本轮下一层三值对账：
#   ①从 entry[0] 串代码侧解析 x/op/y/z（宽松抓数字串，解析放代码侧，规避 PIT-1852）；
#   ②复算 v'=x op y，核对 entry[1] == round(v',4)（脚本复算期望值忠实度）；
#   ③核对 z 与 v' 确不满足相等（上游 bad 判定阈值成立，不该入 bad 的反向放行方向零观测）；
#   ④多操作数截断（左部运算符>1）、解析失败、多等式串收集为现象分层。
# 口径边界：复刻上游二元正则口径，左部多操作数只取首数与等号前末数，不重新累加全部项；
#   复算只支持 + - * / 与整数小数，分数/百分号/单位算式不纳入解析。
import os, sys, json

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
HERE = os.path.dirname(os.path.abspath(__file__))

rows = []
for line in open(os.path.join(RG, 'p514_chains.jsonl')):
    if line.strip():
        rows.append(json.loads(line))

OP_MAP = {'+': '+', '-': '-', '*': '*', '/': '/',
          'x': '*', 'X': '*', '×': '*', '÷': '/'}
NUM_CHARS = set('0123456789,./-')


def parse_num(s):
    t = s.replace(',', '').strip()
    if t in ('', '.', '/', '-'):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def extract_num_tokens(seg):
    # 代码侧扫连续数字片段（含逗号/点/斜杠/负号），不交给正则可选分组
    toks, cur = [], ''
    for ch in seg:
        if ch in NUM_CHARS:
            cur += ch
        else:
            if cur:
                toks.append(cur)
                cur = ''
    if cur:
        toks.append(cur)
    return toks


def parse_entry(blob):
    # 复刻上游二元结构：按 = 切左右；左部找首个运算符；x=首数，y=等号前末数，z=右半首数
    parts = blob.split('=')
    if len(parts) != 2:
        return None, dict(reason='eq_count_%d' % len(parts))
    left, right = parts[0], parts[1]
    nums = extract_num_tokens(left)
    rnums = extract_num_tokens(right)
    if len(nums) < 2 or not rnums:
        return None, dict(reason='token_lack', nums=nums, rnums=rnums)
    op_pos = None
    op_ch = None
    for i, ch in enumerate(left):
        if ch in OP_MAP:
            op_pos, op_ch = i, OP_MAP[ch]
            break
    if op_pos is None:
        return None, dict(reason='no_op')
    x = parse_num(nums[0])
    y = parse_num(nums[-1])
    z = parse_num(rnums[0])
    if x is None or y is None or z is None:
        return None, dict(reason='num_parse_fail')
    # 左部运算符个数（多操作数截断现象）
    left_op_count = sum(1 for ch in left if ch in OP_MAP)
    return dict(x=x, op=op_ch, y=y, z=z, left_op_count=left_op_count,
                nums=nums, rnums=rnums), None


def recompute(x, op, y):
    if op == '+':
        return x + y
    if op == '-':
        return x - y
    if op == '*':
        return x * y
    if op == '/':
        return x / y if y != 0 else None
    return None


agg = dict(entry_total=0, entry1_match=0, threshold_ok=0,
           parse_fail=0, multi_op=0, eq_count_other=0)
anomalies = []
details = []

for r in rows:
    qid = r['qid']
    for j, seg in enumerate(r['bad_detail']):
        for e in seg:
            agg['entry_total'] += 1
            blob, v1 = e[0], e[1]
            parsed, perr = parse_entry(blob)
            if perr:
                agg['parse_fail'] += 1
                anomalies.append(dict(qid=qid, kind='parse_fail', detail=perr, blob=blob))
                continue
            v = recompute(parsed['x'], parsed['op'], parsed['y'])
            if v is None:
                agg['parse_fail'] += 1
                anomalies.append(dict(qid=qid, kind='recompute_fail', blob=blob))
                continue
            v_round = round(v, 4)
            entry1_ok = isinstance(v1, (int, float)) and not isinstance(v1, bool) \
                and abs(v1 - v_round) <= 1e-6 + 1e-6 * abs(v_round)
            if entry1_ok:
                agg['entry1_match'] += 1
            else:
                anomalies.append(dict(qid=qid, kind='entry1_mismatch',
                                      blob=blob, expect=v_round, got=v1))
            thr = abs(v - parsed['z']) > 1e-6 + 1e-6 * abs(parsed['z'])
            if thr:
                agg['threshold_ok'] += 1
            else:
                anomalies.append(dict(qid=qid, kind='mis_kept',
                                      blob=blob, v=v, z=parsed['z']))
            if parsed['left_op_count'] > 1:
                agg['multi_op'] += 1
            details.append(dict(qid=qid, blob=blob, x=parsed['x'], op=parsed['op'],
                                y=parsed['y'], z=parsed['z'], v=v_round,
                                entry1=v1, entry1_match=entry1_ok, threshold_ok=thr,
                                left_op_count=parsed['left_op_count']))

report = dict(agg=agg, anomalies=anomalies, details=details)
with open(os.path.join(HERE, 'p866_entry_triple_value_audit.json'), 'w') as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print(json.dumps(agg, ensure_ascii=False, indent=2))
print('anomalies:', len(anomalies))
for a in anomalies:
    print(' ', a)
