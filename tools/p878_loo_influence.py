# p878_loo_influence.py
# 开路者 878 轮：题内步序趋势的 leave-one-out 杠杆台账（纯本地静态）。
# 承接 877：877 发现 BAD 组 back-front 差值主要由 q2 单题极端值撑，本轮把「单题主导」量化到题级。
# 问题：逐题剔除后，组均值 back-front 差值是否改向、收缩多少；哪道题对组均值方向拉动最大。
# 口径与 877 完全一致：题内 vp 按 line 归一化 r=(line-lmin)/(lmax-lmin)，单 vp r=0.5；front/mid/back 三段；
# 每题 diff=back_mean-front_mean；位置归一化只在本载体本 vp 集合内做，不跨载体比 line 绝对值；UNJ 与零 vp 单列 excluded。
# 统计全代码侧（均值、LOO 重算、边际贡献、符号翻转、收缩比），无 re 调用；只读落盘 vp。
# 判读边界：BAD n 2-3 小样本，LOO 杠杆只记现象不升格显著性；vp 多点不独立（PIT-1769/1771）；line 坐标合法性待 v3 正文回存复核。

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
                              "ent": v.get("ent"), "top1_p": v.get("top1_p"),
                              "digit_lp_mean": v.get("digit_lp_mean")})
        out.append({"qid": r["qid"], "label": r["label"], "v4_label": r["v4_label"],
                    "n_vp": len(vp), "items": items})
    return out


def per_q_diff(per_q, label_key, clue):
    """与 877 trend 同口径：每题 front/back 均值与 back-front 差值。"""
    members = []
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
        members.append({"qid": q["qid"], "tag": tag,
                        "front_mean": round(statistics.fmean(front), 4),
                        "back_mean": round(statistics.fmean(back), 4),
                        "diff": round(diff, 4)})
    return members, excluded


def loo_group(members, tag):
    grp = [x for x in members if x["tag"] == tag]
    vals = [x["diff"] for x in grp]
    n = len(vals)
    if n == 0:
        return {"n": 0, "orig_mean": None, "members": [], "flip_count": 0,
                "sign_kept_count": 0, "top_leverage": None}
    orig = statistics.fmean(vals)
    rows = []
    for x in grp:
        rest_idx = [v for i, v in enumerate(vals) if grp[i]["qid"] != x["qid"]]
        loo = statistics.fmean(rest_idx) if rest_idx else None
        contrib = x["diff"] - orig
        flip = None
        shrink = None
        if loo is not None and abs(orig) > 1e-12:
            flip = (loo * orig) < 0
            shrink = round(abs(loo) / abs(orig), 4)
        rows.append({"qid": x["qid"], "diff": x["diff"], "contrib": round(contrib, 4),
                     "loo_mean": round(loo, 4) if loo is not None else None,
                     "sign_flip": flip, "shrink_ratio": shrink})
    rows.sort(key=lambda z: abs(z["contrib"]), reverse=True)
    flips = sum(1 for z in rows if z["sign_flip"])
    kept = sum(1 for z in rows if z["sign_flip"] is False)
    top = rows[0]
    return {"n": n, "orig_mean": round(orig, 4), "members": rows,
            "flip_count": flips, "sign_kept_count": kept,
            "top_leverage": {"qid": top["qid"], "contrib": top["contrib"],
                             "loo_mean": top["loo_mean"], "sign_flip": top["sign_flip"],
                             "shrink_ratio": top["shrink_ratio"]}}


def analyze(per_q, label_key, clue):
    members, excluded = per_q_diff(per_q, label_key, clue)
    return {"n_q": len(members), "excluded": excluded,
            "BAD": loo_group(members, "BAD"), "OK": loo_group(members, "OK")}


result = {"carriers": {}}
for carrier, fn in FILES.items():
    rows = load(os.path.join(REPORTS, fn))
    per_q = per_q_pos(rows)
    own_key = OWN[carrier]
    other_key = "v4_label" if own_key == "label" else "label"
    result["carriers"][carrier] = {"own_label_key": own_key, "calibers": {}}
    for caliber, key in (("own", own_key), ("other", other_key)):
        result["carriers"][carrier]["calibers"][caliber] = {
            c: analyze(per_q, key, c) for c in CLUES}

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p878_loo_influence.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for carrier, cr in result["carriers"].items():
    print("==", carrier, "own=", cr["own_label_key"])
    for caliber, cc in cr["calibers"].items():
        print("  [%s]" % caliber)
        for c in CLUES:
            a = cc[c]
            for tag in ("BAD", "OK"):
                g = a[tag]
                tl = g["top_leverage"]
                print("    %-5s %-3s n=%d orig=%s flip=%d kept=%d top=%s contrib=%s loo=%s" % (
                    c, tag, g["n"], g["orig_mean"], g["flip_count"], g["sign_kept_count"],
                    tl["qid"] if tl else None, tl["contrib"] if tl else None,
                    tl["loo_mean"] if tl else None))
print("written", out_path)
