# p820 单边尺子与对级同质映射普查（纯本地静态，不加载模型，不调 API）
# 接景华 1928：941 单边尺子（成立时说话，不成立闭嘴）；942 对级同质（外推半径只到同一对）
# 数值域映射：
#   信号 S = v3 末值与 v4 末值近邻相等（tol 1e-6），题级对错以 v4_label（末值尺 v5）为准
#   四格：S成立且OK / S成立且BAD / S不成立且OK / S不成立且BAD / UNJ 单列
#   对级同质：两端标签一致（剔除 UNJ），翻转题列明细
import json, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
P761 = os.path.join(BASE, "p761_value_points.jsonl")
P762 = os.path.join(BASE, "p762_value_points.jsonl")
P817 = "/home/user/Doubao/chats/38439031943973378/p817/p817_thirdstate_revised.json"
OUT = "/home/user/Doubao/chats/38439031943973378/p820/p820_single_sided_ruler.json"

TOL = 1e-6

def near(a, b):
    if a is None or b is None:
        return False
    return abs(a - b) <= TOL

def load_jsonl(path):
    rows = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            rows[d["qid"]] = d
    return rows

v3 = load_jsonl(P761)
v4 = load_jsonl(P762)
ts = json.load(open(P817))

qids = sorted(set(v3) & set(v4))
assert len(qids) == 20, "样本数应为20，实际 %d" % len(qids)

rows = []
for q in qids:
    a, b = v3[q], v4[q]
    f3, f4 = a.get("model_final"), b.get("model_final")
    gold = a.get("gold_final")
    l3, l4 = a.get("label"), b.get("v4_label") or a.get("v4_label")
    s_eq = near(f3, f4)
    rows.append({
        "qid": q,
        "v3_final": f3,
        "v4_final": f4,
        "gold_final": gold,
        "v3_label": l3,
        "v4_label": l4,
        "S_equal": s_eq,
        "gold_hit_v4": near(f4, gold) if gold is not None else None,
        "bucket": next((t["bucket"] for t in ts["table"] if t["qid"] == q), None),
    })

# 四格（以 v4_label 为题级对错；UNJ 单列）
cell = {"S_eq_OK": [], "S_eq_BAD": [], "S_neq_OK": [], "S_neq_BAD": [], "UNJ": []}
for r in rows:
    if r["v4_label"] == "UNJ":
        cell["UNJ"].append(r["qid"])
    elif r["S_equal"]:
        cell["S_eq_OK" if r["v4_label"] == "OK" else "S_eq_BAD"].append(r["qid"])
    else:
        cell["S_neq_OK" if r["v4_label"] == "OK" else "S_neq_BAD"].append(r["qid"])

n_eq = len(cell["S_eq_OK"]) + len(cell["S_eq_BAD"])
n_neq = len(cell["S_neq_OK"]) + len(cell["S_neq_BAD"])
n_ok = len(cell["S_eq_OK"]) + len(cell["S_neq_OK"])
n_bad = len(cell["S_eq_BAD"]) + len(cell["S_neq_BAD"])
# precision(S -> OK)；recall(OK 被 S 覆盖)
prec_eq_ok = len(cell["S_eq_OK"]) / n_eq if n_eq else None
recall_ok_eq = len(cell["S_eq_OK"]) / n_ok if n_ok else None
# 反过来：S 不成立时对错分布（闭嘴检验：若 neq 里 OK/BAD 混存，S 不成立确实不能反证）
neq_ok_ratio = len(cell["S_neq_OK"]) / n_neq if n_neq else None

# 对级同质：两端标签一致（题级不可判 q11 单列，不计入一致率）
same_lab, flip_lab, unj_lab = [], [], []
for r in rows:
    if r["v4_label"] == "UNJ":
        unj_lab.append(r["qid"])
        continue
    if r["v3_label"] == r["v4_label"]:
        same_lab.append(r["qid"])
    else:
        flip_lab.append(r["qid"])

# S 成立但两端都错（同型重复候选，PIT-1828）
eq_bad = [r for r in rows if r["S_equal"] and r["v4_label"] == "BAD"]
# S 成立且两端同值且都对
eq_ok = [r for r in rows if r["S_equal"] and r["v4_label"] == "OK"]

summary = {
    "anchor": {"pure_pool": 514, "sample": 20, "v3": len(v3), "v4": len(v4)},
    "signal": "S_equal = v3_final ≈ v4_final, tol=1e-6",
    "cells": {k: len(v) for k, v in cell.items()},
    "cell_qids": {k: v for k, v in cell.items()},
    "precision_S_to_OK": prec_eq_ok,
    "recall_OK_covered_by_S": recall_ok_eq,
    "neq_OK_ratio": neq_ok_ratio,
    "n_eq": n_eq, "n_neq": n_neq, "n_ok": n_ok, "n_bad": n_bad,
    "label_consistency": {"same": same_lab, "flip": flip_lab, "unj": unj_lab,
                          "same_rate": len(same_lab) / (len(same_lab) + len(flip_lab)) if (same_lab or flip_lab) else None},
    "eq_bad_same_value": [{"qid": r["qid"], "v": r["v4_final"], "gold": r["gold_final"]} for r in eq_bad],
    "eq_ok": [{"qid": r["qid"], "v": r["v4_final"], "gold": r["gold_final"]} for r in eq_ok],
}

# 三要件自检
checks = {
    "rows_20": len(rows) == 20,
    "cells_total_20": sum(len(v) for v in cell.values()) == 20,
    "consistency_total_20": len(same_lab) + len(flip_lab) + len(unj_lab) == 20,
}
summary["selfcheck"] = checks
assert all(checks.values()), "自检未通过: %s" % checks

json.dump(summary, open(OUT, "w"), ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
