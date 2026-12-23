# p931: 标注 gate v5 复算器——修 PIT-1861 三元截断（左部序列累加），在 20 题链上复跑，对照 930 人工金标
# 本地代码侧解析：正则只抓宽松数字串，op/负号/分数判定全放代码侧，规避 MCP 正则规范化坑
import json, os, re, hashlib

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = "/home/user/Doubao/chats/38439031943973378/p931"

NUMSTR = re.compile(r'[\d,./]+')
OPSET = set('+-*/xX×')

def clean_num(s):
    s = s.replace('$', '').replace(',', '').replace('%', '').strip()
    if '/' in s:
        return None  # 分数（如 155/18）不进等式复算
    try:
        return float(s)
    except ValueError:
        return None

def eval_left(nums, ops):
    # 左结合：((a op b) op c)；与上游 eval 口径一致，不做优先级
    v = nums[0]
    for op, n in zip(ops, nums[1:]):
        if op in ('*', 'x', 'X', '×'):
            v = v * n
        elif op == '/':
            if n == 0:
                return None
            v = v / n
        elif op == '+':
            v = v + n
        elif op == '-':
            v = v - n
        else:
            return None
    return v

def bad_of(seg):
    # 代码侧解析：按 '=' 定位，右部取首个数字串；左部回溯 op/数字串交替
    b = []
    for eq in [i for i, ch in enumerate(seg) if ch == '=']:
        right_m = NUMSTR.search(seg, eq + 1)
        if not right_m:
            continue
        z = clean_num(right_m.group(0))
        if z is None:
            continue
        left = seg[:eq]
        toks = []
        for m in NUMSTR.finditer(left):
            toks.append(('num', m.start(), m.group(0)))
        for i, ch in enumerate(left):
            if ch in OPSET:
                toks.append(('op', i, ch))
        toks.sort(key=lambda t: t[1])
        nums, ops = [], []
        expect_num = True
        ok = True
        for kind, _, val in toks:
            if kind == 'num':
                if not expect_num:
                    ok = False
                    break
                f = clean_num(val)
                if f is None:
                    ok = False
                    break
                nums.append(f)
                expect_num = False
            else:
                if expect_num:
                    ok = False
                    break
                ops.append(val)
                expect_num = True
        if not ok or len(nums) < 2 or len(ops) != len(nums) - 1:
            continue
        v = eval_left(nums, ops)
        if v is None:
            continue
        if abs(v - z) > 1e-6 + 1e-6 * abs(z):
            b.append([left.strip() + ' = ' + right_m.group(0), round(v, 4)])
    return b

def main():
    chains = [json.loads(l) for l in open(os.path.join(REPORTS, "p514_chains.jsonl"))]
    audit = json.load(open(os.path.join(REPORTS, "p930_audit_step_annotation.json")))
    gold = {c['qid']: c for c in audit['cases']}

    cases = []
    for r in chains:
        qid = r['qid']
        text = r['text']
        # 分段按换行切：段界不改变 EQ 命中集合（等式行多整行一条），句切 lookbehind 不进推仓脚本
        segs = text.split('\n')
        bads = [bad_of(s) for s in segs]
        n_bad = sum(len(b) for b in bads)
        first_err = next((i for i, b in enumerate(bads) if b), None)
        bad_detail = [b for b in bads if b]
        g = gold[qid]
        cases.append({
            "qid": qid,
            "gold_verdict": g['verdict'],
            "gold_label": g['v4_label'],
            "v5_n_bad": n_bad,
            "v5_first_err": first_err,
            "v5_bad_detail": bad_detail,
            "gold_final": g['gold_final'],
            "model_final": g['model_final'],
        })

    # 混淆表：金标 BAD（非 UNJ）= 正例；规则 n_bad>0 判 BAD。UNJ 单列
    tp = fn = fp = tn = unj = 0
    for c in cases:
        if c['gold_verdict'] == 'unjudgeable':
            unj += 1
            continue
        gold_bad = c['gold_label'] == 'BAD'
        rule_bad = c['v5_n_bad'] > 0
        if gold_bad and rule_bad:
            tp += 1
        elif gold_bad and not rule_bad:
            fn += 1
        elif (not gold_bad) and rule_bad:
            fp += 1
        else:
            tn += 1

    n = tp + fn + fp + tn
    recall = tp / (tp + fn) if (tp + fn) else None
    precision = tp / (tp + fp) if (tp + fp) else None
    accuracy = (tp + tn) / n if n else None

    out = {
        "round": 931,
        "rule_version": "v5_seq_left_accum",
        "fix": "PIT-1861：EQ 左部序列累加（>=2 操作数），不再二元截断首项",
        "confusion": {"TP": tp, "FN": fn, "FP": fp, "TN": tn, "UNJ": unj},
        "metrics": {"recall": recall, "precision": precision, "accuracy": accuracy, "n": n},
        "cases": cases,
    }
    os.makedirs(BASE, exist_ok=True)
    out_path = os.path.join(BASE, "p931_audit_step_annotation.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("confusion", out["confusion"])
    print("metrics", out["metrics"])
    for c in cases:
        print(c['qid'], c['gold_label'], c['gold_verdict'], "v5_n_bad=", c['v5_n_bad'],
              "detail=", c['v5_bad_detail'])
    print("md5", hashlib.md5(open(out_path, "rb").read()).hexdigest())

if __name__ == "__main__":
    main()
