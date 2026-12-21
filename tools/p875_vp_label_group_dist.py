# p875_vp_label_group_dist.py
# 开路者 875 轮：vp 线索按题级末值对错标签分组的分布对照台账（纯本地静态）。
# 口径：题级标签把题内全部 vp 点归组；分 vp 点级与题级均值两层；UNJ 单列不并入 BAD。
# 只读取落盘 vp，不复刻围栏正则、不自建复算器；统计全代码侧，无 re 调用。
# 判读边界：组均值差不等于单项区分度（PIT-1769/1771/1789），vp 多点不独立，只记现象分层。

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
# 载体自身口径：p761 用 v3 label，p762（旧链重放）用 v4_label
OWN = {"p761": "label", "p762": "v4_label"}


def percentile(xs, p):
    if not xs:
        return None
    xs = sorted(xs)
    if len(xs) == 1:
        return xs[0]
    k = (len(xs) - 1) * p
    f = int(k)
    c = min(f + 1, len(xs) - 1)
    if f == c:
        return xs[f]
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and abs(x) != float("inf")


def stat(xs):
    xs = [x for x in xs if finite(x)]
    if not xs:
        return {"n": 0, "mean": None, "median": None, "q25": None, "q75": None, "min": None, "max": None}
    return {
        "n": len(xs),
        "mean": round(statistics.fmean(xs), 4),
        "median": round(statistics.median(xs), 4),
        "q25": round(percentile(xs, 0.25), 4),
        "q75": round(percentile(xs, 0.75), 4),
        "min": round(min(xs), 4),
        "max": round(max(xs), 4),
    }


def load(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def group_by(rows, label_key):
    groups = {}
    per_q = []
    for r in rows:
        tag = r[label_key]
        vp = r.get("vp", [])
        clue_vals = {c: [] for c in CLUES}
        for v in vp:
            for c in CLUES:
                f = FIELD[c]
                if finite(v.get(f)):
                    clue_vals[c].append(v[f])
        qid = r["qid"]
        ent_m = statistics.fmean(clue_vals["ent"]) if clue_vals["ent"] else None
        tp_m = statistics.fmean(clue_vals["top1_p"]) if clue_vals["top1_p"] else None
        dlp_m = statistics.fmean(clue_vals["dlp"]) if clue_vals["dlp"] else None
        per_q.append({
            "qid": qid,
            "label": r["label"],
            "v4_label": r["v4_label"],
            "n_vp": len(vp),
            "ent_mean": round(ent_m, 4) if ent_m is not None else None,
            "top1_p_mean": round(tp_m, 4) if tp_m is not None else None,
            "dlp_mean": round(dlp_m, 4) if dlp_m is not None else None,
        })
        g = groups.setdefault(tag, {"n_q": 0, "vp_vals": {c: [] for c in CLUES}, "q_ent": [], "q_tp": [], "q_dlp": []})
        g["n_q"] += 1
        for c in CLUES:
            g["vp_vals"][c].extend(clue_vals[c])
        if ent_m is not None:
            g["q_ent"].append(ent_m)
        if tp_m is not None:
            g["q_tp"].append(tp_m)
        if dlp_m is not None:
            g["q_dlp"].append(dlp_m)
    out = {}
    for tag, g in groups.items():
        out[tag] = {
            "n_q": g["n_q"],
            "n_vp": len(g["vp_vals"]["ent"]),
            "vp_level": {c: stat(g["vp_vals"][c]) for c in CLUES},
            "question_level": {
                "ent": stat(g["q_ent"]),
                "top1_p": stat(g["q_tp"]),
                "dlp": stat(g["q_dlp"]),
            },
        }
    return out, per_q


result = {"carriers": {}, "per_qid": {}}
for carrier, fn in FILES.items():
    rows = load(os.path.join(REPORTS, fn))
    own_key = OWN[carrier]
    other_key = "v4_label" if own_key == "label" else "label"
    by_own, per_q = group_by(rows, own_key)
    by_other, _ = group_by(rows, other_key)
    result["carriers"][carrier] = {
        "own_label_key": own_key,
        "by_own": by_own,
        "by_other": by_other,
    }
    result["per_qid"][carrier] = per_q

out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p875_vp_label_group_dist.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 打印要点
for carrier, cr in result["carriers"].items():
    print("==", carrier, "own=", cr["own_label_key"])
    for tag, g in cr["by_own"].items():
        print("  [%s] n_q=%d n_vp=%d" % (tag, g["n_q"], g["n_vp"]))
        for c in CLUES:
            v = g["vp_level"][c]
            q = g["question_level"][c]
            print("    %-9s vp mean=%s med=%s | q-level mean=%s med=%s" % (c, v["mean"], v["median"], q["mean"], q["median"]))
print("written", out_path)
