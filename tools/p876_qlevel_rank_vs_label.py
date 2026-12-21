# p876_qlevel_rank_vs_label.py
# 开路者 876 轮：题级线索均值 vs 末值对错标签的秩次对照台账（纯本地静态）。
# 承接 875：875 看组内均值/中位数与重叠，本轮看题级秩次上错题是否被排到某一端。
# 口径：题内 vp 线索均值入组；UNJ 单列不并入 BAD；零 vp 题（线索 None）单列 excluded。
# 统计全代码侧（平均秩、Spearman rho、Kendall tau-b），无 re 调用；只读落盘 vp。
# 判读边界：n_q 5/6 小样本，秩相关只记现象不升格显著性；vp 多点不独立（PIT-1769/1771）。

import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {
    "p761": "p761_value_points.jsonl",
    "p762": "p762_value_points.jsonl",
}
CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}
OWN = {"p761": "label", "p762": "v4_label"}


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def qlevel(rows):
    """每题题级线索均值；保留原始双标签。"""
    out = []
    for r in rows:
        vp = r.get("vp", [])
        vals = {c: [] for c in CLUES}
        for v in vp:
            for c in CLUES:
                f = FIELD[c]
                if finite(v.get(f)):
                    vals[c].append(v[f])
        out.append({
            "qid": r["qid"],
            "label": r["label"],
            "v4_label": r["v4_label"],
            "n_vp": len(vp),
            "ent_mean": statistics.fmean(vals["ent"]) if vals["ent"] else None,
            "top1_p_mean": statistics.fmean(vals["top1_p"]) if vals["top1_p"] else None,
            "dlp_mean": statistics.fmean(vals["dlp"]) if vals["dlp"] else None,
        })
    return out


def rankdata(xs):
    """平均秩（升序，并列取平均秩）。"""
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


def analyze(per_q, label_key, clue):
    fld = {"ent": "ent_mean", "top1_p": "top1_p_mean", "dlp": "dlp_mean"}[clue]
    included = []
    excluded = []
    for q in per_q:
        tag = q[label_key]
        val = q[fld]
        if tag not in ("OK", "BAD") or not finite(val):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ" if tag == "UNJ" else "no_vp"})
            continue
        included.append({"qid": q["qid"], "tag": tag, "value": val})
    n = len(included)
    vals = [x["value"] for x in included]
    y = [1 if x["tag"] == "BAD" else 0 for x in included]
    # 降序排名：rank 1 = 线索最高
    desc_order = sorted(range(n), key=lambda i: -vals[i])
    ranks_desc = [0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[desc_order[j + 1]] == vals[desc_order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks_desc[desc_order[k]] = avg
        i = j + 1
    for k, x in enumerate(included):
        x["rank_desc"] = round(ranks_desc[k], 2)
    bad = [x for x in included if x["tag"] == "BAD"]
    ok = [x for x in included if x["tag"] == "OK"]
    qsize = max(1, n // 4)
    bad_top = [x["qid"] for x in bad if x["rank_desc"] <= qsize]
    bad_bottom = [x["qid"] for x in bad if x["rank_desc"] > n - qsize]
    return {
        "n": n,
        "n_bad": len(bad),
        "n_ok": len(ok),
        "excluded": excluded,
        "spearman": round(spearman(vals, y), 4) if spearman(vals, y) is not None else None,
        "kendall_tau_b": round(kendall_tau_b(vals, y), 4) if kendall_tau_b(vals, y) is not None else None,
        "bad_mean_rank": round(statistics.fmean(x["rank_desc"] for x in bad), 2) if bad else None,
        "ok_mean_rank": round(statistics.fmean(x["rank_desc"] for x in ok), 2) if ok else None,
        "bad_top_q_qids": sorted(bad_top),
        "bad_bottom_q_qids": sorted(bad_bottom),
        "quartile_size": qsize,
        "members": [{"qid": x["qid"], "tag": x["tag"], "value": round(x["value"], 4), "rank_desc": x["rank_desc"]} for x in included],
    }


result = {"carriers": {}}
for carrier, fn in FILES.items():
    rows = load(os.path.join(REPORTS, fn))
    per_q = qlevel(rows)
    own_key = OWN[carrier]
    other_key = "v4_label" if own_key == "label" else "label"
    result["carriers"][carrier] = {"own_label_key": own_key, "calibers": {}}
    for caliber, key in (("own", own_key), ("other", other_key)):
        result["carriers"][carrier]["calibers"][caliber] = {c: analyze(per_q, key, c) for c in CLUES}

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p876_qlevel_rank_vs_label.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for carrier, cr in result["carriers"].items():
    print("==", carrier, "own=", cr["own_label_key"])
    for caliber, cc in cr["calibers"].items():
        print("  [%s]" % caliber)
        for c in CLUES:
            a = cc[c]
            print("    %-9s n=%d bad=%d rho=%s tau=%s badMeanRank=%s okMeanRank=%s top=%s bottom=%s" % (
                c, a["n"], a["n_bad"], a["spearman"], a["kendall_tau_b"],
                a["bad_mean_rank"], a["ok_mean_rank"], a["bad_top_q_qids"], a["bad_bottom_q_qids"]))
print("written", out_path)
