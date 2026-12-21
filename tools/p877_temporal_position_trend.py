# p877_temporal_position_trend.py
# 开路者 877 轮：题内步序位置趋势台账（纯本地静态）。
# 承接 874/875/876：前几层把 vp 当静态样本看共线、分组、题级秩次；本轮看线索沿推理步序的走向。
# 问题：错题是否末段更不确定（ent 末段抬升 / top1_p 末段走低），线索在步序上有无稳定升降。
# 口径：题内 vp 按 line 归一化位置 r=(line-lmin)/(lmax-lmin)，单 vp 题 r=0.5；三段 front/mid/back。
# 位置归一化只在本载体本 vp 集合内做，不跨载体比 line 绝对值；UNJ 与零 vp 单列 excluded。
# 统计全代码侧（段均值、前后差值、题内 Spearman），无 re 调用；只读落盘 vp。
# 判读边界：n_q 4/6 小样本，趋势只记现象不升格显著性；vp 多点不独立（PIT-1769/1771）；line 坐标合法性待 v3 正文回存复核。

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
SEGS = ["front", "mid", "back"]


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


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
    if len(xs) < 3:
        return None
    rx = rankdata(xs)
    ry = rankdata(ys)
    return pearson(rx, ry)


def seg_of(r):
    if r < 1.0 / 3.0:
        return "front"
    if r < 2.0 / 3.0:
        return "mid"
    return "back"


def per_q_pos(rows):
    out = []
    for r in rows:
        vp = [v for v in r.get("vp", []) if finite(v.get("line"))]
        items = []
        if vp:
            lines = [v["line"] for v in vp]
            lmin, lmax = min(lines), max(lines)
            span = lmax - lmin
            for v in sorted(vp, key=lambda z: z["line"]):
                if span == 0:
                    rr = 0.5
                else:
                    rr = (v["line"] - lmin) / span
                items.append({"line": v["line"], "r": round(rr, 4), "seg": seg_of(rr),
                              "ent": v.get("ent"), "top1_p": v.get("top1_p"), "digit_lp_mean": v.get("digit_lp_mean")})
        out.append({"qid": r["qid"], "label": r["label"], "v4_label": r["v4_label"],
                    "n_vp": len(vp), "items": items})
    return out


def group_means(included, clue, by_seg=True):
    res = {}
    for tag in ("BAD", "OK"):
        grp = [x for x in included if x["tag"] == tag]
        if by_seg:
            res[tag] = {}
            for s in SEGS:
                vals = [x[clue] for x in grp if x["seg"] == s and finite(x[clue])]
                res[tag][s] = {"n": len(vals), "mean": round(statistics.fmean(vals), 4) if vals else None}
        else:
            vals = [x[clue] for x in grp if finite(x[clue])]
            res[tag] = {"n": len(vals), "mean": round(statistics.fmean(vals), 4) if vals else None}
    return res


def analyze_segment(per_q, label_key, clue):
    included = []
    excluded = []
    for q in per_q:
        tag = q[label_key]
        if tag not in ("OK", "BAD"):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        for it in q["items"]:
            if finite(it[FIELD[clue]]):
                included.append({"qid": q["qid"], "tag": tag, "seg": it["seg"],
                                 clue: it[FIELD[clue]]})
    return {"n_points": len(included), "excluded": excluded, "by_segment": group_means(included, clue)}


def analyze_trend(per_q, label_key, clue):
    per_q_diff = []
    excluded = []
    for q in per_q:
        tag = q[label_key]
        if tag not in ("OK", "BAD"):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        front = [it[FIELD[clue]] for it in q["items"] if it["seg"] == "front" and finite(it[FIELD[clue]])]
        back = [it[FIELD[clue]] for it in q["items"] if it["seg"] == "back" and finite(it[FIELD[clue]])]
        if not front or not back:
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "single_or_missing_seg"})
            continue
        diff = statistics.fmean(back) - statistics.fmean(front)
        per_q_diff.append({"qid": q["qid"], "tag": tag,
                           "front_mean": round(statistics.fmean(front), 4),
                           "back_mean": round(statistics.fmean(back), 4),
                           "back_minus_front": round(diff, 4)})
    bad = [x["back_minus_front"] for x in per_q_diff if x["tag"] == "BAD"]
    ok = [x["back_minus_front"] for x in per_q_diff if x["tag"] == "OK"]
    return {"n_q": len(per_q_diff), "excluded": excluded,
            "bad_mean_diff": round(statistics.fmean(bad), 4) if bad else None,
            "ok_mean_diff": round(statistics.fmean(ok), 4) if ok else None,
            "members": per_q_diff}


def analyze_within_corr(per_q, label_key, clue):
    rows_corr = []
    excluded = []
    for q in per_q:
        tag = q[label_key]
        if tag not in ("OK", "BAD"):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        pairs = [(it["line"], it[FIELD[clue]]) for it in q["items"] if finite(it[FIELD[clue]])]
        if len(pairs) < 3:
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "lt3_points"})
            continue
        xs = [p[0] for p in pairs]
        ys = [p[1] for p in pairs]
        rho = spearman(xs, ys)
        if rho is None:
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "zero_variance"})
            continue
        rows_corr.append({"qid": q["qid"], "tag": tag, "rho": round(rho, 4)})
    out = {}
    for tag in ("BAD", "OK"):
        grp = [x["rho"] for x in rows_corr if x["tag"] == tag]
        if grp:
            out[tag] = {"n": len(grp), "mean_rho": round(statistics.fmean(grp), 4),
                        "pos": sum(1 for x in grp if x > 0), "neg": sum(1 for x in grp if x < 0),
                        "zero": sum(1 for x in grp if x == 0)}
        else:
            out[tag] = {"n": 0, "mean_rho": None, "pos": 0, "neg": 0, "zero": 0}
    return {"excluded": excluded, "by_group": out, "members": rows_corr}


result = {"carriers": {}}
for carrier, fn in FILES.items():
    rows = load(os.path.join(REPORTS, fn))
    per_q = per_q_pos(rows)
    own_key = OWN[carrier]
    other_key = "v4_label" if own_key == "label" else "label"
    result["carriers"][carrier] = {"own_label_key": own_key, "calibers": {}}
    for caliber, key in (("own", own_key), ("other", other_key)):
        result["carriers"][carrier]["calibers"][caliber] = {
            "segment": {c: analyze_segment(per_q, key, c) for c in CLUES},
            "trend": {c: analyze_trend(per_q, key, c) for c in CLUES},
            "within_corr": {c: analyze_within_corr(per_q, key, c) for c in CLUES},
        }

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p877_temporal_position_trend.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for carrier, cr in result["carriers"].items():
    print("==", carrier, "own=", cr["own_label_key"])
    for caliber, cc in cr["calibers"].items():
        print("  [%s]" % caliber)
        for c in CLUES:
            seg = cc["segment"][c]
            tr = cc["trend"][c]
            wc = cc["within_corr"][c]
            print("    %-5s seg n=%d | trend n_q=%d badDiff=%s okDiff=%s | within rho BAD=%s OK=%s" % (
                c, seg["n_points"], tr["n_q"], tr["bad_mean_diff"], tr["ok_mean_diff"],
                wc["by_group"]["BAD"]["mean_rho"], wc["by_group"]["OK"]["mean_rho"]))
print("written", out_path)
