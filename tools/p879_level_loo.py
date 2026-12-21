# p879_level_loo.py
# 开路者 879 轮：题级水平均值的 leave-one-out 杠杆台账（纯本地静态）。
# 承接 878：878 做了题内趋势层（back-front 差值）LOO，本轮对偶补水平层——
# 876 已核题级均值秩次近零，本轮逐题剔除后看 BAD/OK 两组水平均值与组差是否改向、收缩多少。
# 问题：水平层的组差是否也由单题撑起；哪道题对 BAD-OK 水平差拉动最大。
# 口径与 876 一致：题级线索均值 = 题内 vp 线索全体 fmean；零 vp / 非有限 None 单列 excluded；
# 位置不归一化（水平层不涉步序）；UNJ 单列不并入 BAD。
# 统计全代码侧（均值、LOO 重算、边际贡献、符号翻转、收缩比），无 re 调用；只读落盘 vp。
# 判读边界：BAD n 3-4 小样本，LOO 杠杆只记现象不升格显著性；vp 多点不独立（PIT-1769/1771）；
# ent/dl 口径偏差未修（PIT-1783）；line 坐标合法性待 v3 正文回存复核。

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
            "means": {c: (statistics.fmean(vals[c]) if vals[c] else None) for c in CLUES},
        })
    return out


def split_members(qs, label_key, clue):
    members, excluded = [], []
    for q in qs:
        tag = q[label_key]
        val = q["means"][clue]
        if tag not in ("OK", "BAD"):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        if val is None:
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "no_vp_or_nonfinite"})
            continue
        members.append({"qid": q["qid"], "tag": tag, "value": round(val, 4)})
    return members, excluded


def group_loo(members, tag, clue):
    grp = [x for x in members if x["tag"] == tag]
    vals = [x["value"] for x in grp]
    n = len(vals)
    if n == 0:
        return {"n": 0, "orig_mean": None, "members": [], "top_leverage": None}
    orig = statistics.fmean(vals)
    rows = []
    for x in grp:
        rest = [v for i, v in enumerate(vals) if grp[i]["qid"] != x["qid"]]
        loo = statistics.fmean(rest) if rest else None
        contrib = x["value"] - orig
        shrink = None
        if loo is not None and abs(orig) > 1e-12:
            shrink = round(abs(loo) / abs(orig), 4)
        rows.append({"qid": x["qid"], "value": x["value"], "contrib": round(contrib, 4),
                     "loo_mean": round(loo, 4) if loo is not None else None,
                     "shrink_ratio": shrink})
    rows.sort(key=lambda z: abs(z["contrib"]), reverse=True)
    top = rows[0]
    return {"n": n, "orig_mean": round(orig, 4), "members": rows,
            "top_leverage": {"qid": top["qid"], "contrib": top["contrib"],
                             "loo_mean": top["loo_mean"], "shrink_ratio": top["shrink_ratio"]}}


def delta_loo(members, clue):
    bad = [x for x in members if x["tag"] == "BAD"]
    ok = [x for x in members if x["tag"] == "OK"]
    bv = [x["value"] for x in bad]
    ov = [x["value"] for x in ok]
    if not bv or not ov:
        return {"n_bad": len(bv), "n_ok": len(ov), "orig_delta": None, "members": [], "top_leverage": None}
    bmean = statistics.fmean(bv)
    omean = statistics.fmean(ov)
    delta = bmean - omean
    rows = []
    for x in members:
        if x["tag"] == "BAD":
            rest_b = [v for i, v in enumerate(bv) if bad[i]["qid"] != x["qid"]]
            b_loo = statistics.fmean(rest_b) if rest_b else None
            d_loo = None if b_loo is None else b_loo - omean
        else:
            rest_o = [v for i, v in enumerate(ov) if ok[i]["qid"] != x["qid"]]
            o_loo = statistics.fmean(rest_o) if rest_o else None
            d_loo = None if o_loo is None else bmean - o_loo
        contrib = delta - d_loo if d_loo is not None else None
        flip = None
        shrink = None
        if d_loo is not None and abs(delta) > 1e-12:
            flip = (d_loo * delta) < 0
            shrink = round(abs(d_loo) / abs(delta), 4)
        rows.append({"qid": x["qid"], "tag": x["tag"], "value": x["value"],
                     "delta_loo": round(d_loo, 4) if d_loo is not None else None,
                     "contrib": round(contrib, 4) if contrib is not None else None,
                     "sign_flip": flip, "shrink_ratio": shrink})
    rows.sort(key=lambda z: abs(z["contrib"]) if z["contrib"] is not None else -1, reverse=True)
    flips = sum(1 for z in rows if z["sign_flip"])
    top = rows[0]
    return {"n_bad": len(bv), "n_ok": len(ov), "orig_delta": round(delta, 4),
            "flip_count": flips, "members": rows,
            "top_leverage": {"qid": top["qid"], "tag": top["tag"], "contrib": top["contrib"],
                             "delta_loo": top["delta_loo"], "sign_flip": top["sign_flip"],
                             "shrink_ratio": top["shrink_ratio"]}}


def analyze(qs, label_key, clue):
    members, excluded = split_members(qs, label_key, clue)
    return {"n_q": len(members), "excluded": excluded,
            "BAD": group_loo(members, "BAD", clue),
            "OK": group_loo(members, "OK", clue),
            "delta": delta_loo(members, clue)}


result = {"carriers": {}}
for carrier, fn in FILES.items():
    rows = load(os.path.join(REPORTS, fn))
    qs = qlevel(rows)
    own_key = OWN[carrier]
    other_key = "v4_label" if own_key == "label" else "label"
    result["carriers"][carrier] = {"own_label_key": own_key, "calibers": {}}
    for caliber, key in (("own", own_key), ("other", other_key)):
        result["carriers"][carrier]["calibers"][caliber] = {
            c: analyze(qs, key, c) for c in CLUES}

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p879_level_loo.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for carrier, cr in result["carriers"].items():
    print("==", carrier, "own=", cr["own_label_key"])
    for caliber, cc in cr["calibers"].items():
        print("  [%s]" % caliber)
        for c in CLUES:
            a = cc[c]
            d = a["delta"]
            tl = d["top_leverage"]
            print("    %-5s delta=%s flip=%d nB=%d nO=%d top=%s(%s) contrib=%s dloo=%s" % (
                c, d["orig_delta"], d["flip_count"], d["n_bad"], d["n_ok"],
                tl["qid"] if tl else None, tl["tag"] if tl else None,
                tl["contrib"] if tl else None, tl["delta_loo"] if tl else None))
            for tag in ("BAD", "OK"):
                g = a[tag]
                gt = g["top_leverage"]
                print("      %-3s n=%d orig=%s top=%s contrib=%s loo=%s shrink=%s" % (
                    tag, g["n"], g["orig_mean"], gt["qid"] if gt else None,
                    gt["contrib"] if gt else None, gt["loo_mean"] if gt else None,
                    gt["shrink_ratio"] if gt else None))
print("written", out_path)
