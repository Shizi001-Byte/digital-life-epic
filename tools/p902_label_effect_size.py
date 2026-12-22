#!/usr/bin/env python3
# p902_label_effect_size.py
# 902 轮：单线索在对错标签条件下的【标准化分离效应量】普查（纯代码侧，无 re 调用）。
# 背景：901 层 A 报了组均值差与区间重叠、层 B 报了题内 z 中位数方向，但没给标准化后的
#       分离强度。本轮补每条线索单独作为二分类信号时能拉开多少：Cohen's d（合并 SD）、
#       点二列相关 r_pb 及其解释方差 r2。只报效应量量级，不做 p 值显著性推断
#       （BAD 单点仅 11 个，统计功效低，扩池后再补显著性层）。
# 两层口径：
#   层 A 混合单点：跨题把所有 vp 点按 BAD/OK 分组（与 901 层 A 同口径）。
#   层 B 题内 z：题内 z=(x-mu)/sigma（sigma=0 记 None 跳过），再按标签分组。
# 标签：v4_label BAD/OK 进主对照；UNJ 单列不并入。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 边界：n=20 两载体；效应量阈值仅作量级描述，不下因果结论；不重判标注对错。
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


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and not math.isnan(x) and not math.isinf(x)


def effect(bad, ok):
    nb, no = len(bad), len(ok)
    out = {"n_B": nb, "n_O": no, "mean_B": None, "mean_O": None,
           "sd_B": None, "sd_O": None, "d": None, "r_pb": None, "r2": None}
    if nb < 2 or no < 2:
        return out
    mb, mo = sum(bad) / nb, sum(ok) / no
    sb, so = statistics.stdev(bad), statistics.stdev(ok)
    pooled = math.sqrt(((nb - 1) * sb * sb + (no - 1) * so * so) / (nb + no - 2))
    out["mean_B"], out["mean_O"] = mb, mo
    out["sd_B"], out["sd_O"] = sb, so
    if pooled > 0:
        out["d"] = (mb - mo) / pooled
    allv = bad + ok
    sd_all = statistics.stdev(allv)
    if sd_all > 0:
        r = (mb - mo) / sd_all * math.sqrt(nb * no / (nb + no) ** 2)
        out["r_pb"] = r
        out["r2"] = r * r
    return out


def level_tag(d):
    if d is None:
        return "n/a"
    a = abs(d)
    if a < 0.2:
        return "small"
    if a < 0.5:
        return "medium"
    if a < 0.8:
        return "large-ish"
    return "large"


def collect(rows):
    by_label = {lab: {c: [] for c in CLUES} for lab in ("BAD", "OK", "UNJ", "None")}
    by_std = {lab: {c: [] for c in CLUES} for lab in ("BAD", "OK", "UNJ", "None")}
    for r in rows:
        lab = r.get("v4_label")
        if lab not in ("BAD", "OK", "UNJ"):
            lab = "None"
        vp = r.get("vp", [])
        qvals = {c: [] for c in CLUES}
        for v in vp:
            for c in CLUES:
                x = v.get(c)
                if finite(x):
                    by_label[lab][c].append(x)
                    qvals[c].append(x)
        qmu, qsd = {}, {}
        for c in CLUES:
            arr = qvals[c]
            if len(arr) >= 2:
                qmu[c] = sum(arr) / len(arr)
                qsd[c] = statistics.stdev(arr)
            else:
                qmu[c], qsd[c] = None, None
        for v in vp:
            for c in CLUES:
                x = v.get(c)
                if not finite(x) or qsd[c] is None:
                    continue
                if qsd[c] == 0:
                    continue
                z = (x - qmu[c]) / qsd[c]
                by_std[lab][c].append(z)
    return by_label, by_std


def layer_report(by):
    res = {}
    for c in CLUES:
        e = effect(by["BAD"][c], by["OK"][c])
        e["d_level"] = level_tag(e["d"])
        res[c] = e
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


def ledger(rows):
    out = []
    for r in rows:
        out.append({"qid": r["qid"], "v4_label": r.get("v4_label"),
                    "n_vp": len(r.get("vp", []))})
    return out


def main():
    rows61 = load(F761)
    rows62 = load(F762)
    lab61, std61 = collect(rows61)
    lab62, std62 = collect(rows62)
    report = {
        "layer_A_mixed_point": {
            "p761": layer_report(lab61),
            "p762": layer_report(lab62),
        },
        "layer_B_withinq_z": {
            "p761": layer_report(std61),
            "p762": layer_report(std62),
        },
        "cross": cross_pair(ledger(rows61), ledger(rows62)),
    }
    out = os.path.join(REPORTS, "p902_label_effect_size.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for layer in ("layer_A_mixed_point", "layer_B_withinq_z"):
        for car in ("p761", "p762"):
            print(layer, car)
            for c in CLUES:
                e = report[layer][car][c]
                print("  ", c, "n_B=%s n_O=%s d=%s r_pb=%s r2=%s"
                      % (e["n_B"], e["n_O"], e["d"], e["r_pb"], e["r2"]))


if __name__ == "__main__":
    main()
