#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p898 抽取回退通道（method）x 标签 x n_vp x 线索水平 交叉分层静态普查（20 比 20）。

背景：863 做过通道归属静态对账，本轮把 method 通道作为分层变量，看兜底通道
（last-line）的题在线索水平 / 落值点密度 / 题内离散上是否系统性不同于 marked 通道，
即兜底是否被「围栏空 / 线索不稳」的题触发；同时记通道 x 标签交叉（哪些 BAD 走了
marked 标记路径仍取错、哪些走了 last-line 兜底取错）。

口径（全代码侧，无正则）：
- 线索：ent / top1_p / digit_lp_mean（dlp）；题级均值 = vp 内有限值均值。
- 题内离散 std：statistics.stdev（n>=2）。
- method 归一：marked / last-line / fraction（fraction 单列，不进通道对比）。
- 标签编码：v4_label BAD=1 / OK=0；label UNJ 与 mf=None 记 None。
- 通道编码旁证：last-line=1, marked=0, fraction=None。
- Spearman：手写并列平均秩；n<3 记 None；非有限跳过。
- 只做现象分层与秩相关，不归因抽取脱节 / 链内算错；不估判别力。
"""
import json
import math
import statistics
from collections import Counter, defaultdict

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CARRIERS = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
TOL = 1e-12


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def clue_mean(vp, key):
    vals = [v[key] for v in vp if finite(v.get(key))]
    return statistics.mean(vals) if vals else None


def clue_std(vp, key):
    vals = [v[key] for v in vp if finite(v.get(key))]
    return statistics.stdev(vals) if len(vals) >= 2 else None


def method_norm(m):
    if m is None:
        return "none"
    if m == "marked":
        return "marked"
    if m == "last-line":
        return "last-line"
    if m.startswith("fraction"):
        return "fraction"
    return "other"


def label_code(v4):
    if v4 == "BAD":
        return 1
    if v4 == "OK":
        return 0
    return None


def ranks(vals):
    """并列平均秩，返回与 vals 等长的秩列表；None 位置占位 None。"""
    idx = [i for i, v in enumerate(vals) if finite(v)]
    sv = sorted((vals[i], i) for i in idx)
    out = [None] * len(vals)
    i = 0
    while i < len(sv):
        j = i
        while j + 1 < len(sv) and sv[j + 1][0] == sv[i][0]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            out[sv[k][1]] = avg
        i = j + 1
    return out


def spearman(x, y):
    pairs = [(a, b) for a, b in zip(x, y) if finite(a) and finite(b)]
    if len(pairs) < 3:
        return None
    rx = ranks([p[0] for p in pairs])
    ry = ranks([p[1] for p in pairs])
    n = len(pairs)
    mx = sum(rx) / n
    my = sum(ry) / n
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((b - my) ** 2 for b in ry)
    if vx <= TOL or vy <= TOL:
        return None
    return round(cov / math.sqrt(vx * vy), 4)


def med(xs):
    xs = [x for x in xs if finite(x)]
    return round(statistics.median(xs), 4) if xs else None


def mean(xs):
    xs = [x for x in xs if finite(x)]
    return round(statistics.mean(xs), 4) if xs else None


def load(fn):
    rows = [json.loads(l) for l in open(f"{BASE}/{fn}") if l.strip()]
    out = []
    for r in rows:
        vp = r.get("vp") or []
        clues = {c: clue_mean(vp, {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}[c]) for c in CLUES}
        stds = {c: clue_std(vp, {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}[c]) for c in CLUES}
        out.append({
            "qid": r["qid"],
            "label": r.get("label"),
            "v4_label": r.get("v4_label"),
            "code": label_code(r.get("v4_label")),
            "mf": r.get("model_final"),
            "gf": r.get("gold_final"),
            "method": method_norm(r.get("model_final_method")),
            "n_vp": len(vp),
            "clues": clues,
            "stds": stds,
        })
    return out


def channel_group(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["method"]].append(r)
    res = {}
    for ch, rs in groups.items():
        labels = [r["code"] for r in rs if finite(r["code"])]
        entry = {
            "n": len(rs),
            "bad": sum(1 for c in labels if c == 1),
            "ok": sum(1 for c in labels if c == 0),
            "unjudgeable": sum(1 for r in rs if not finite(r["code"])),
            "n_vp_mean": mean([r["n_vp"] for r in rs]),
            "n_vp_median": med([r["n_vp"] for r in rs]),
        }
        for c in CLUES:
            entry[c + "_mean"] = mean([r["clues"][c] for r in rs])
            entry[c + "_median"] = med([r["clues"][c] for r in rs])
            entry[c + "_std_mean"] = mean([r["stds"][c] for r in rs])
        res[ch] = entry
    return res


def channel_label_cross(rows):
    cross = defaultdict(lambda: Counter())
    for r in rows:
        cross[r["method"]][r["v4_label"] or "NA"] += 1
    return {k: dict(v) for k, v in cross.items()}


def side_spearman(rows):
    rows = [r for r in rows if finite(r["code"]) and r["method"] in ("marked", "last-line")]
    ch_code = [1 if r["method"] == "last-line" else 0 for r in rows]
    out = {"n": len(rows)}
    out["ch_vs_label"] = spearman(ch_code, [r["code"] for r in rows])
    out["ch_vs_nvp"] = spearman(ch_code, [r["n_vp"] for r in rows])
    for c in CLUES:
        out["ch_vs_" + c] = spearman(ch_code, [r["clues"][c] for r in rows])
    return out


def main():
    result = {"carriers": {}, "cross_carrier": {}}
    loaded = {}
    for c, fn in CARRIERS.items():
        rows = load(fn)
        loaded[c] = rows
        result["carriers"][c] = {
            "per_question": [
                {k: v for k, v in r.items()} for r in rows
            ],
            "channel_group": channel_group(rows),
            "channel_label_cross": channel_label_cross(rows),
            "side_spearman": side_spearman(rows),
        }

    a, b = loaded["p761"], loaded["p762"]
    bmap = {r["qid"]: r for r in b}
    same, diff, detail = 0, 0, []
    for ra in a:
        rb = bmap[ra["qid"]]
        if ra["method"] == rb["method"]:
            same += 1
        else:
            diff += 1
            detail.append({"qid": ra["qid"], "p761": ra["method"], "p762": rb["method"],
                           "p761_label": ra["v4_label"], "p762_label": rb["v4_label"]})
    result["cross_carrier"] = {"same_method": same, "diff_method": diff, "diff_detail": detail}

    out = f"{BASE}/p898_method_channel_layer.json"
    with open(out, "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("written", out)
    print("cross same", same, "diff", diff, detail)


if __name__ == "__main__":
    main()
