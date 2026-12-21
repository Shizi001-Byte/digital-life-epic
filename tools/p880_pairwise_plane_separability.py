#!/usr/bin/env python3
# p880_pairwise_plane_separability.py
# 880 主线：标签条件下线索两两平面可分性静态普查（题级水平均值口径，对齐 879）。
# 背景：874 无标签 PCA 证线索组有效维度 ~1；875-879 在组均值/秩次/趋势/LOO 上均未分出对错。
# 本轮补一层：把每题水平均值投到三个两两平面，按 BAD/OK 着色，静态数
#   1) 各轴范围区间重叠比（交集/并集）；
#   2) OK 包围盒内 BAD 点数、BAD 包围盒内 OK 点数；
#   3) 最近邻距离：BAD->最近OK 与 OK->OK 内部最近邻，距离比（<1 表示 BAD 被 OK 围住）。
# 只记现象，不下线性可分结论；n=20 小样本，不估 AUROC/精度。
# 口径：题级水平均值=题内 vp 线索全体 fmean；零 vp/非有限 None 单列 excluded；UNJ 不并入 BAD。
# 标准化：平面两轴用全样本 mean/std 做 z-score（std=0 置 1），再算包围盒与欧氏距离。
# 纯代码侧统计，无正则调用。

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
PAIRS = [("ent", "top1_p"), ("ent", "dlp"), ("top1_p", "dlp")]


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def load_q(fname):
    qs = []
    with open(os.path.join(REPORTS, fname), "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                qs.append(json.loads(line))
    return qs


def level_means(q):
    """题内 vp 线索全体 fmean；缺值返回 None。"""
    out = {}
    for c in CLUES:
        vals = [vp[FIELD[c]] for vp in q.get("vp", []) if is_num(vp.get(FIELD[c]))]
        out[c] = statistics.fmean(vals) if vals else None
    return out


def split(qs, key):
    bad, ok, excluded = [], [], []
    for q in qs:
        tag = q.get(key)
        if tag == "UNJ":
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "UNJ"})
            continue
        means = level_means(q)
        if any(means[c] is None for c in CLUES):
            excluded.append({"qid": q["qid"], "tag": tag, "reason": "no_vp_or_nonfinite"})
            continue
        if tag == "BAD":
            bad.append({"qid": q["qid"], "means": means})
        elif tag == "OK":
            ok.append({"qid": q["qid"], "means": means})
    return bad, ok, excluded


def zscore(vals_by_clue, clue):
    """全样本 z-score；返回每题该线索标准化值的 dict qid->z。"""
    xs = [v for v in vals_by_clue if v is not None]
    mu = statistics.fmean(xs) if xs else 0.0
    sd = statistics.pstdev(xs) if len(xs) > 1 else 0.0
    if not is_num(sd) or sd == 0:
        sd = 1.0
    return {qid: (v - mu) / sd if v is not None else None for qid, v in vals_by_clue.items()}


def box_overlap_axis(b_lo, b_hi, o_lo, o_hi):
    lo = max(b_lo, o_lo)
    hi = min(b_hi, o_hi)
    inter = max(0.0, hi - lo)
    union = (b_hi - b_lo) + (o_hi - o_lo) - inter
    return inter / union if union > 0 else 1.0


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(len(a))))


def analyze_pair(bad, ok, c1, c2):
    # 收集标准化坐标
    raw = {}
    for g, grp in (("BAD", bad), ("OK", ok)):
        for m in grp:
            raw[m["qid"]] = (m["means"][c1], m["means"][c2])
    vals1 = {qid: raw[qid][0] for qid in raw}
    vals2 = {qid: raw[qid][1] for qid in raw}
    z1 = zscore(vals1, c1)
    z2 = zscore(vals2, c2)
    B = [(z1[m["qid"]], z2[m["qid"]], m["qid"]) for m in bad]
    O = [(z1[m["qid"]], z2[m["qid"]], m["qid"]) for m in ok]

    res = {"BAD_n": len(B), "OK_n": len(O)}
    if len(B) < 1 or len(O) < 1:
        return res

    # 轴范围与重叠比（标准化空间）
    def rng(P, i):
        return (min(p[i] for p in P), max(p[i] for p in P))
    b1, b2 = rng(B, 0), rng(B, 1)
    o1, o2 = rng(O, 0), rng(O, 1)
    res["axis_overlap"] = {
        c1: round(box_overlap_axis(*b1, *o1), 4),
        c2: round(box_overlap_axis(*b2, *o2), 4),
    }

    # 包围盒（矩形）
    def in_box(p, box):
        (lo1, hi1), (lo2, hi2) = box
        return lo1 - 1e-12 <= p[0] <= hi1 + 1e-12 and lo2 - 1e-12 <= p[1] <= hi2 + 1e-12
    o_box = (o1, o2)
    b_box = (b1, b2)
    res["BAD_inside_OK_box"] = sorted(p[2] for p in B if in_box(p, o_box))
    res["OK_inside_BAD_box"] = sorted(p[2] for p in O if in_box(p, b_box))
    res["BAD_outside_OK_box"] = sorted(p[2] for p in B if not in_box(p, o_box))

    # 最近邻距离
    def nn(p, P):
        d = min(dist(p, q) for q in P if q[2] != p[2])
        return d
    bo = [nn(p, O) for p in B]
    oo = [nn(p, O) for p in O]
    res["nn_BAD_to_OK"] = [round(d, 4) for d in bo]
    res["nn_OK_to_OK"] = [round(d, 4) for d in oo]
    res["nn_ratio_median"] = round(statistics.fmean(bo) / statistics.fmean(oo), 4) if oo else None
    res["nn_BAD_to_OK_mean"] = round(statistics.fmean(bo), 4)
    res["nn_OK_to_OK_mean"] = round(statistics.fmean(oo), 4)
    return res


def run():
    out = {"carriers": {}}
    for carrier, fname in IN_FILES.items():
        qs = load_q(fname)
        out["carriers"][carrier] = {"n_q": len(qs), "calibers": {}}
        for calib, key in (("own", OWN[carrier]), ("other", OTHER[carrier])):
            bad, ok, excluded = split(qs, key)
            planes = {f"{a}__{b}": analyze_pair(bad, ok, a, b) for a, b in PAIRS}
            out["carriers"][carrier]["calibers"][calib] = {
                "label_key": key,
                "BAD_n": len(bad), "OK_n": len(ok),
                "excluded": excluded,
                "planes": planes,
            }
    return out


if __name__ == "__main__":
    res = run()
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p880_pairwise_plane_separability.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    # 打印摘要
    for c, cv in res["carriers"].items():
        for cal, cd in cv["calibers"].items():
            print(f"== {c} {cal} {cd['label_key']} BAD={cd['BAD_n']} OK={cd['OK_n']} excl={len(cd['excluded'])}")
            for pn, p in cd["planes"].items():
                if "nn_ratio_median" not in p:
                    continue
                print(f"   {pn}: axis_ov={p['axis_overlap']} BAD_in_OK={p['BAD_inside_OK_box']} "
                      f"nn_ratio={p['nn_ratio_median']} nn_BAD_OK={p['nn_BAD_to_OK_mean']} nn_OK_OK={p['nn_OK_to_OK_mean']}")
