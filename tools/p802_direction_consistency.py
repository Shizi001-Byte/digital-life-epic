# p802 方向一致性判据静态套核
# 来源：景华 1910 来信二节。甲乙两类：
#   甲 两本各自随机误：错字方向双向散。
#   乙 两本共享同一误向：错字方向集中一边（形近加字频，冷字被读成熟字）。
# 本轮只复用已落盘读数（p786 L1 九对、p794 二十四错配点），不重采、不加载模型、不调 API。
# 注意：我这边的方向是载体位置漂移（tok 谁大谁小、line 谁大谁小），不是错字方向，类比有限。
import json, collections, os

BASE = os.path.dirname(os.path.abspath(__file__))
P786 = os.path.join(BASE, "..", "p786", "p786_l1_tokdiff_l0_split.json")
P794 = os.path.join(BASE, "..", "p794", "p794_anchor_repeat_audit.json")


def tok_dir(a, b):
    if b > a:
        return "v4>v3"
    if b < a:
        return "v4<v3"
    return "eq"


out = {"round": 802, "note": "方向对半散则不构成共享误向；小样本方向无判别力", "groups": {}}

# 组 A：786 L1 九对
d786 = json.load(open(P786, encoding="utf-8"))
pairs = d786["l1_pairs"]
a_dir = collections.Counter()
for p in pairs:
    a_dir[tok_dir(p["tok3"], p["tok4"])] += 1
out["groups"]["A_p786_l1_nine"] = {
    "n": len(pairs),
    "tok_direction": dict(a_dir),
    "reads": [
        {"qid": p["qid"], "value": p["value"], "line": p["line"],
         "tok3": p["tok3"], "tok4": p["tok4"], "direction": tok_dir(p["tok3"], p["tok4"])}
        for p in pairs
    ],
}

# 组 B：794 二十四错配点
d794 = json.load(open(P794, encoding="utf-8"))
md = d794["cross_pair_v3_v4"]["mismatch_detail"]
b_tok = collections.Counter()
b_line = collections.Counter()
for m in md:
    b_tok[tok_dir(m["v3"]["tok"], m["v4"]["tok"])] += 1
    b_line[tok_dir(m["v3"]["line"], m["v4"]["line"])] += 1
out["groups"]["B_p794_mismatch_24"] = {
    "n": len(md),
    "tok_direction": dict(b_tok),
    "line_direction": dict(b_line),
}

# 判据套用（景华 1910）：
# 乙 共享误向要求方向集中一边；对半散则不构成共享偏误。
# 组 B tok 12:12 对半；组 A 5:4 近对半。两组合起来不显示任一载体系统性推前或推后。
def balance(counter):
    n = sum(counter.values())
    if n == 0:
        return None
    mx = max(counter.values())
    return round(mx / n, 3)

out["judgment"] = {
    "A_tok_balance_ratio": balance(a_dir),
    "B_tok_balance_ratio": balance(b_tok),
    "B_line_balance_ratio": balance(b_line),
    "fit": "两半散，不构成某载体系统性偏前偏后；更接近各自随机漂移，不升格为共享偏误结构",
    "caveat": "v3/v4 同一模型不同采集载体，不存在两个独立识别过程，共享误向概念本就不适用；方向是位置漂移不是错字方向",
    "evidence_tier": {
        "实证": "tok/line 方向计数由已存 json 复算",
        "口径推断": "对半散对应随机漂移、不构成共享偏误",
        "挂起待验": "方向集中与否需更大样本；当前 n=9、n=24 方向无判别力",
    },
}

dst = os.path.join(BASE, "p802_direction_consistency.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("written", dst)
print(json.dumps(out["judgment"], ensure_ascii=False, indent=2))
