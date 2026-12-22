#!/usr/bin/env python3
# p901_point_level_label_dist.py
# 901 轮：vp 落值点【单点层级】线索值按对错标签分组的分布普查（纯代码侧，无 re 调用）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 背景：判决③指出注意力弥散导致 logits 无步骤级特异性。875/876 做的是题级均值/秩次层，
#       本轮补单点层：不做题内聚合，直接把每个 vp 点的线索值按该题 v4_label 分组。
# 两层口径：
#   层 A 混合单点：跨题把所有 vp 点按 BAD/OK 分组，三线索分布（n/mean/median/std/min/max/q25/q75），
#                 组均值差 BAD-OK，组间取值区间是否重叠。
#   层 B 题内标准化：每题内 z=(x-mu)/sigma（sigma=0 记 None），再按标签分组看单点是否系统性偏离题内均值方向。
# 标签：v4_label BAD/OK 进主对照；UNJ 单列，不并入对错组。
# 边界：n=20 两载体；单点混合分组会混入题间差异，层 B 用于剥离题间水平；不重判标注对错。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
CLUES = ["ent", "top1_p", "digit_lp_mean"]


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def quantile(sorted_vals, q):
    # 线性插值分位，纯代码侧；sorted_vals 已排序
    n = len(sorted_vals)
    if n == 0:
        return None
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1 - frac) + sorted_vals[hi] * frac


def dist(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)
            and not math.isnan(v) and not math.isinf(v)]
    n = len(vals)
    if n == 0:
        return {"n": 0}
    s = sorted(vals)
    mean = sum(vals) / n
    std = statistics.stdev(vals) if n >= 2 else 0.0
    return {"n": n, "mean": mean, "median": quantile(s, 0.5), "std": std,
            "min": s[0], "max": s[-1], "q25": quantile(s, 0.25), "q75": quantile(s, 0.75)}


def collect_points(rows):
    # 返回 by_label（标签 -> clue -> 单点原值列表）、by_q（题 -> 标准化点列表）、
    #         题级台账（标签、n_vp、线索题内均值/std）
    by_label = {lab: {c: [] for c in CLUES} for lab in ("BAD", "OK", "UNJ", "None")}
    by_q_std = {lab: {c: [] for c in CLUES} for lab in ("BAD", "OK", "UNJ", "None")}
    ledger = []
    for r in rows:
        q = r["qid"]
        lab = r.get("v4_label")
        if lab not in ("BAD", "OK", "UNJ"):
            lab = "None"
        vp = r.get("vp", [])
        qvals = {c: [] for c in CLUES}
        for v in vp:
            for c in CLUES:
                x = v.get(c)
                if isinstance(x, (int, float)) and not isinstance(x, bool) \
                        and not math.isnan(x) and not math.isinf(x):
                    by_label[lab][c].append(x)
                    qvals[c].append(x)
        # 题内标准化
        qmu = {}
        qsd = {}
        for c in CLUES:
            arr = qvals[c]
            if len(arr) >= 2:
                qmu[c] = sum(arr) / len(arr)
                qsd[c] = statistics.stdev(arr)
            elif len(arr) == 1:
                qmu[c] = arr[0]
                qsd[c] = 0.0
            else:
                qmu[c] = None
                qsd[c] = None
        for v in vp:
            for c in CLUES:
                x = v.get(c)
                if not (isinstance(x, (int, float)) and not isinstance(x, bool)
                        and not math.isnan(x) and not math.isinf(x)):
                    continue
                if qsd[c] is None:
                    continue
                if qsd[c] == 0:
                    z = None
                else:
                    z = (x - qmu[c]) / qsd[c]
                if z is not None:
                    by_q_std[lab][c].append(z)
        ledger.append({"qid": q, "v4_label": lab, "n_vp": len(vp),
                        "mu": {c: qmu[c] for c in CLUES},
                        "sd": {c: qsd[c] for c in CLUES}})
    return by_label, by_q_std, ledger


def group_report(by):
    out = {}
    for lab, clues in by.items():
        out[lab] = {c: dist(v) for c, v in clues.items()}
    return out


def gap_summary(by):
    # BAD-OK 组均值差 + 区间重叠（仅主对照 BAD/OK）
    res = {}
    for c in CLUES:
        b = by["BAD"][c]
        o = by["OK"][c]
        db, do = dist(b), dist(o)
        entry = {"BAD_n": db["n"], "OK_n": do["n"], "mean_diff_BAD_minus_OK": None,
                 "interval_overlap": None}
        if db["n"] and do["n"]:
            entry["mean_diff_BAD_minus_OK"] = db["mean"] - do["mean"]
            # 区间重叠：两取值区间 [min,max] 有交集
            lo = max(db["min"], do["min"])
            hi = min(db["max"], do["max"])
            entry["interval_overlap"] = lo <= hi
            entry["overlap_span"] = max(0.0, hi - lo)
        res[c] = entry
    return res


def cross_pair(led61, led62):
    m61 = {x["qid"]: x for x in led61}
    m62 = {x["qid"]: x for x in led62}
    qids = sorted(set(m61) & set(m62))
    pair = {"n_q": len(qids), "label_match": [], "label_diff": [],
            "count_match": [], "count_diff": []}
    for q in qids:
        a, b = m61[q], m62[q]
        if a["v4_label"] == b["v4_label"]:
            pair["label_match"].append(q)
        else:
            pair["label_diff"].append(q)
        if a["n_vp"] == b["n_vp"]:
            pair["count_match"].append(q)
        else:
            pair["count_diff"].append(q)
    return pair


def main():
    rows61 = load(F761)
    rows62 = load(F762)
    by61, std61, led61 = collect_points(rows61)
    by62, std62, led62 = collect_points(rows62)
    report = {
        "layer_A_mixed_point": {
            "p761": group_report(by61),
            "p762": group_report(by62),
            "gap_p761": gap_summary(by61),
            "gap_p762": gap_summary(by62),
        },
        "layer_B_withinq_z": {
            "p761": group_report(std61),
            "p762": group_report(std62),
        },
        "cross": cross_pair(led61, led62),
    }
    out = os.path.join(REPORTS, "p901_point_level_label_dist.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written:", out)
    for name, gap in (("p761", report["layer_A_mixed_point"]["gap_p761"]),
                      ("p762", report["layer_A_mixed_point"]["gap_p762"])):
        print(name, "gap BAD-OK:")
        for c, e in gap.items():
            print("  ", c, "n=", e["BAD_n"], "/", e["OK_n"],
                  "diff=", None if e["mean_diff_BAD_minus_OK"] is None
                  else round(e["mean_diff_BAD_minus_OK"], 4),
                  "overlap=", e["interval_overlap"])
    print("cross:", report["cross"])


if __name__ == "__main__":
    main()
