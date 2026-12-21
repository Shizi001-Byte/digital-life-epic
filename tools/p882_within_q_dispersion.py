#!/usr/bin/env python3
# p882_within_q_dispersion.py
# 882 主线：题内步间离散度静态普查（对齐 876/877/879 口径）。
# 背景：874 共线/PCA、875 分组分布、876 题级秩次、877 题内前后趋势、878 趋势 LOO、
#       879 水平均值 LOO、880 两两平面可分、881 三维空间距离，都在看“链落在哪、
#       整体成不成簇”；本轮补一层：每条链内部线索在步与步之间散不散（离散度）。
# 度量（每题每线索，题内 vp 数值序列）：
#   1) std 样本标准差（n>=2，否则 None）；
#   2) range 极差 max-min（n>=1）；
#   3) iqr 四分位距 Q3-Q1（线性插值，对齐 875/881）；
#   4) cv 变异系数 std/|mean|（mean 非零非有限，否则 None）。
# 对照：BAD/OK 各离散度量组均值、组差 delta=BAD-OK、Spearman/Kendall 秩相关、
#       LOO 剔单题杠杆（sign_flip/shrink_ratio，对齐 879）；另算同题 std 与 mean 的
#       Spearman，判断“散不散”是否独立于“高/低不确定”。
# 纯代码侧统计，无正则调用；非有限跳过；UNJ 不并入 BAD；零 vp/全非有限单列 excluded。
# n=20 小样本，只记现象，不升格可分性/判别力结论。

import json
import math
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
IN_FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}
OWN = {"p761": "label", "p762": "v4_label"}
OTHER = {"p761": "v4_label", "p762": "label"}
DISP = ["std", "range", "iqr", "cv"]


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def quant(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    k = (len(s) - 1) * q
    lo = math.floor(k)
    hi = math.ceil(k)
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (k - lo)


def disp(vals):
    """题内离散度四度量。vals 已剔非有限。"""
    n = len(vals)
    if n == 0:
        return {"n": 0, "mean": None, "std": None, "range": None, "iqr": None, "cv": None}
    mean = statistics.fmean(vals)
    std = statistics.stdev(vals) if n >= 2 else None
    rng = max(vals) - min(vals)
    q3 = quant(vals, 0.75)
    q1 = quant(vals, 0.25)
    iqr = q3 - q1
    cv = None
    if std is not None and finite(mean) and abs(mean) > 1e-12:
        cv = std / abs(mean)
    return {"n": n, "mean": mean, "std": std, "range": rng, "iqr": iqr, "cv": cv}


def per_question(rows):
    out = []
    for r in rows:
        seq = {c: [] for c in CLUES}
        for v in r.get("vp", []):
            for c in CLUES:
                f = FIELD[c]
                if finite(v.get(f)):
                    seq[c].append(v[f])
        entry = {"qid": r["qid"], "label": r["label"], "v4_label": r["v4_label"], "n_vp": len(r.get("vp", []))}
        for c in CLUES:
            entry[c] = disp(seq[c])
        out.append(entry)
    return out


def rankdata(xs):
    n = len(xs)
    order = sorted(range(n), key=lambda i: xs[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(a, b):
    n = len(a)
    if n < 2:
        return None
    ma = statistics.fmean(a)
    mb = statistics.fmean(b)
    sa = sum((x - ma) ** 2 for x in a)
    sb = sum((y - mb) ** 2 for y in b)
    if sa == 0 or sb == 0:
        return None
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    return cov / (sa * sb) ** 0.5


def spearman(xs, ys):
    if len(xs) < 2:
        return None
    rx = rankdata(xs)
    ry = rankdata(ys)
    return pearson(rx, ry)


def kendall_tau_b(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    conc = disc = 0
    tx = ty = 0
    for i in range(n):
        for j in range(i + 1, n):
            dx = (xs[i] > xs[j]) - (xs[i] < xs[j])
            dy = (ys[i] > ys[j]) - (ys[i] < ys[j])
            if dx == 0 and dy == 0:
                continue
            if dx == 0:
                tx += 1
                continue
            if dy == 0:
                ty += 1
                continue
            if dx * dy > 0:
                conc += 1
            else:
                disc += 1
    n0 = n * (n - 1) / 2.0
    denom = ((n0 - tx) * (n0 - ty)) ** 0.5
    if denom == 0:
        return None
    return (conc - disc) / denom


def split(qs, key):
    bad, ok, excluded = [], [], []
    for q in qs:
        tag = q.get(key)
        if tag == "UNJ":
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        # 任一线索无可用序列即排除（与 881 口径一致）
        if any(q[c]["n"] == 0 for c in CLUES):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "no_vp_or_nonfinite"})
            continue
        if tag == "BAD":
            bad.append(q)
        elif tag == "OK":
            ok.append(q)
    return bad, ok, excluded


def group_mean(members, clue, metric):
    vals = [m[clue][metric] for m in members if finite(m[clue][metric])]
    return statistics.fmean(vals) if vals else None


def loo_delta(bad, ok, clue, metric):
    """剔单题看组差杠杆，对齐 879。"""
    bv = [{"qid": b["qid"], "tag": "BAD", "value": b[clue][metric]} for b in bad]
    ov = [{"qid": o["qid"], "tag": "OK", "value": o[clue][metric]} for o in ok]
    bv = [x for x in bv if finite(x["value"])]
    ov = [x for x in ov if finite(x["value"])]
    if not bv or not ov:
        return {"n_bad": len(bv), "n_ok": len(ov), "orig_delta": None, "members": []}
    bmean = statistics.fmean(x["value"] for x in bv)
    omean = statistics.fmean(x["value"] for x in ov)
    delta = bmean - omean
    members = []
    for x in bv:
        rest = [z["value"] for z in bv if z["qid"] != x["qid"]]
        b_loo = statistics.fmean(rest) if rest else None
        d_loo = None if b_loo is None else b_loo - omean
        members.append({"qid": x["qid"], "tag": "BAD", "value": x["value"],
                        "delta_loo": d_loo, "contrib": None if d_loo is None else delta - d_loo,
                        "sign_flip": None if d_loo is None else (d_loo * delta < 0),
                        "shrink_ratio": None if d_loo is None or abs(delta) <= 1e-12 else round(abs(d_loo) / abs(delta), 4)})
    for x in ov:
        rest = [z["value"] for z in ov if z["qid"] != x["qid"]]
        o_loo = statistics.fmean(rest) if rest else None
        d_loo = None if o_loo is None else bmean - o_loo
        members.append({"qid": x["qid"], "tag": "OK", "value": x["value"],
                        "delta_loo": d_loo, "contrib": None if d_loo is None else delta - d_loo,
                        "sign_flip": None if d_loo is None else (d_loo * delta < 0),
                        "shrink_ratio": None if d_loo is None or abs(delta) <= 1e-12 else round(abs(d_loo) / abs(delta), 4)})
    members.sort(key=lambda z: abs(z["contrib"]) if z["contrib"] is not None else -1, reverse=True)
    flips = sum(1 for z in members if z["sign_flip"])
    return {"n_bad": len(bv), "n_ok": len(ov), "orig_delta": round(delta, 4),
            "flip_count": flips, "members": members,
            "top_leverage": {"qid": members[0]["qid"], "tag": members[0]["tag"],
                             "contrib": members[0]["contrib"], "delta_loo": members[0]["delta_loo"],
                             "sign_flip": members[0]["sign_flip"], "shrink_ratio": members[0]["shrink_ratio"]}}


def analyze(bad, ok):
    res = {"BAD_n": len(bad), "OK_n": len(ok), "by_clue": {}}
    if not bad or not ok:
        return res
    for c in CLUES:
        cres = {}
        for metric in DISP:
            bm = group_mean(bad, c, metric)
            om = group_mean(ok, c, metric)
            delta = None if (bm is None or om is None) else bm - om
            # 秩相关：离散度量 vs 标签（BAD=1/OK=0）
            xs, ys = [], []
            for m in bad:
                if finite(m[c][metric]):
                    xs.append(m[c][metric])
                    ys.append(1)
            for m in ok:
                if finite(m[c][metric]):
                    xs.append(m[c][metric])
                    ys.append(0)
            sp = spearman(xs, ys)
            kt = kendall_tau_b(xs, ys)
            cres[metric] = {
                "BAD_mean": None if bm is None else round(bm, 4),
                "OK_mean": None if om is None else round(om, 4),
                "delta_BAD_minus_OK": None if delta is None else round(delta, 4),
                "spearman": None if sp is None else round(sp, 4),
                "kendall_tau_b": None if kt is None else round(kt, 4),
                "loo": loo_delta(bad, ok, c, metric),
            }
        # 同题 std 与 mean 的 Spearman：离散是否独立于水平位置
        sx, sm = [], []
        for m in bad + ok:
            if finite(m[c]["std"]) and finite(m[c]["mean"]):
                sx.append(m[c]["std"])
                sm.append(m[c]["mean"])
        cres["std_vs_mean_spearman"] = None if spearman(sx, sm) is None else round(spearman(sx, sm), 4)
        res["by_clue"][c] = cres
    return res


def run():
    out = {"carriers": {}}
    for carrier, fname in IN_FILES.items():
        qs = per_question(load(os.path.join(REPORTS, fname)))
        out["carriers"][carrier] = {"n_q": len(qs), "calibers": {}}
        for calib, key in (("own", OWN[carrier]), ("other", OTHER[carrier])):
            bad, ok, excluded = split(qs, key)
            res = analyze(bad, ok)
            res["label_key"] = key
            res["excluded"] = excluded
            out["carriers"][carrier]["calibers"][calib] = res
    return out


if __name__ == "__main__":
    res = run()
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p882_within_q_dispersion.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    for c, cv in res["carriers"].items():
        for cal, cd in cv["calibers"].items():
            print("== %s %s %s BAD=%d OK=%d excl=%d" % (c, cal, cd["label_key"], cd["BAD_n"], cd["OK_n"], len(cd["excluded"])))
            if "by_clue" in cd:
                for clue, cc in cd["by_clue"].items():
                    line = "   %s" % clue
                    for metric in DISP:
                        m = cc[metric]
                        line += " | %s d=%s rho=%s" % (metric, m["delta_BAD_minus_OK"], m["spearman"])
                    line += " | std~mean rho=%s" % cc["std_vs_mean_spearman"]
                    print(line)
