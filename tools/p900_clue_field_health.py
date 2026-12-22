#!/usr/bin/env python3
# p900_clue_field_health.py
# 900 轮：vp 落值点线索字段健康度静态普查（纯代码侧，无 re 调用）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 核查：三线索 ent / top1_p / digit_lp_mean 的缺失、非有限（NaN/Inf）、类型异常、
#       值域越界（ent<0、top1_p 不在 [0,1]、digit_lp_mean 为正或零）、
#       top1_is_digit 真假计数；边界题（n_vp=0/1）单列；按 v4_label 分组；跨载体配对。
# 口径：只核字段层数值健全性，不重判末值对错与标注对错（对错挂起 PIT-1861/1862）。
import json, os, math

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


def classify(x):
    # 返回状态标签：missing / finite / nan / inf / bool / other
    if x is None:
        return "missing"
    if isinstance(x, bool):
        return "bool"
    if isinstance(x, (int, float)):
        if math.isnan(x):
            return "nan"
        if math.isinf(x):
            return "inf"
        return "finite"
    return "other"


def range_flags(clue, x):
    # 值域越界标记（仅 finite 数值判定）
    flags = []
    if clue == "ent" and x < 0:
        flags.append("ent_neg")
    if clue == "top1_p" and (x < 0 or x > 1):
        flags.append("tp_out01")
    if clue == "digit_lp_mean":
        if x > 0:
            flags.append("dlp_pos")
        elif x == 0:
            flags.append("dlp_zero")
    return flags


def audit_q(r):
    q = r["qid"]
    vp = r.get("vp", [])
    res = {
        "qid": q,
        "v4_label": r.get("v4_label"),
        "label": r.get("label"),
        "n_vp": len(vp),
        "boundary": "empty" if len(vp) == 0 else ("single" if len(vp) == 1 else "normal"),
        "clues": {},
        "digit_true": 0,
        "digit_false": 0,
        "digit_ratio": None,
        "range_flags": [],
    }
    for clue in CLUES:
        c = {"n": len(vp), "missing": 0, "nan": 0, "inf": 0, "bool": 0, "other": 0,
             "finite": 0, "min": None, "max": None, "mean": None, "flags": []}
        vals = []
        for v in vp:
            x = v.get(clue) if clue in v else None
            st = classify(x)
            c[st] += 1
            if st == "finite":
                vals.append(x)
                c["flags"].extend(range_flags(clue, x))
        if vals:
            c["min"] = min(vals)
            c["max"] = max(vals)
            c["mean"] = sum(vals) / len(vals)
        res["clues"][clue] = c
    for v in vp:
        if v.get("top1_is_digit"):
            res["digit_true"] += 1
        else:
            res["digit_false"] += 1
    if vp:
        res["digit_ratio"] = res["digit_true"] / len(vp)
    for clue in CLUES:
        res["range_flags"].extend(res["clues"][clue]["flags"])
    return res


def summarize(rows):
    out = {"n_q": len(rows), "boundary": {"empty": [], "single": [], "normal": []},
           "by_label": {}, "totals": {}}
    by_q = {r["qid"]: audit_q(r) for r in rows}
    for q, a in by_q.items():
        out["boundary"][a["boundary"]].append(q)
    for clue in CLUES:
        out["totals"][clue] = {"missing": 0, "nan": 0, "inf": 0, "bool": 0, "other": 0,
                               "finite": 0, "flags": []}
        for a in by_q.values():
            c = a["clues"][clue]
            for k in ("missing", "nan", "inf", "bool", "other", "finite"):
                out["totals"][clue][k] += c[k]
            out["totals"][clue]["flags"].extend(c["flags"])
    labels = sorted({a["v4_label"] for a in by_q.values()}, key=lambda x: str(x))
    for lab in labels:
        sub = [a for a in by_q.values() if a["v4_label"] == lab]
        entry = {"n_q": len(sub), "flags": [], "digit_true": 0, "digit_false": 0}
        for a in sub:
            entry["flags"].extend(a["range_flags"])
            entry["digit_true"] += a["digit_true"]
            entry["digit_false"] += a["digit_false"]
        out["by_label"][str(lab)] = entry
    return out, by_q


def cross_pair(by61, by62):
    qids = sorted(set(by61) & set(by62))
    pair = {"n_q": len(qids), "count_match": [], "count_diff": [],
            "ent_extreme": {"p761": None, "p762": None}, "digit_diff": []}
    for q in qids:
        a, b = by61[q], by62[q]
        match = all(a["clues"][c]["n"] == b["clues"][c]["n"] for c in CLUES)
        (pair["count_match"] if match else pair["count_diff"]).append(q)
        if a["digit_true"] != b["digit_true"]:
            pair["digit_diff"].append(q)
    # ent 极值点（题内 max ent）
    def ent_extreme(by):
        best_q, best_v = None, None
        for q, a in by.items():
            m = a["clues"]["ent"]["max"]
            if m is not None and (best_v is None or m > best_v):
                best_q, best_v = q, m
        return {"qid": best_q, "ent_max": best_v}
    pair["ent_extreme"]["p761"] = ent_extreme(by61)
    pair["ent_extreme"]["p762"] = ent_extreme(by62)
    return pair


def main():
    rows61 = load(F761)
    rows62 = load(F762)
    s61, by61 = summarize(rows61)
    s62, by62 = summarize(rows62)
    report = {
        "carriers": {"p761": s61, "p762": s62},
        "cross": cross_pair(by61, by62),
    }
    out = os.path.join(REPORTS, "p900_clue_field_health.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written:", out)
    for name, s in (("p761", s61), ("p762", s62)):
        print(name, "n_q=", s["n_q"], "boundary=", {k: v for k, v in s["boundary"].items()})
        for clue in CLUES:
            t = s["totals"][clue]
            print("  ", clue, {k: t[k] for k in ("missing", "nan", "inf", "bool", "other", "finite")},
                  "flags=", t["flags"])
    print("cross:", report["cross"])


if __name__ == "__main__":
    main()
