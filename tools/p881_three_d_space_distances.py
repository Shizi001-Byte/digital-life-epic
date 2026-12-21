#!/usr/bin/env python3
# p881_three_d_space_distances.py
# 881 主线：三维全线索空间距离静态普查（题级水平均值口径，对齐 879/880）。
# 背景：874 无标签 PCA 证线索组有效维度 ~1；875-879 单线索/秩次/趋势/LOO 未分出对错；
#       880 证三个两两二维投影平面上 BAD/OK 不可分（nn_ratio 全 <1）。
# 本轮补一层：880 只看两两投影二维，投影重叠可能掩盖三维分离；本轮把每题水平均值
# 放到 ent/top1_p/dlp 三轴全空间，静态数：
#   1) 类心欧氏距离（BAD 心 vs OK 心，标准化空间）；
#   2) 到类心距离：BAD 到 OK 心 / OK 到 OK 心，对称方向同理；
#   3) 三维最近邻：BAD->最近OK、OK->OK 内部最近邻，距离比（<1 表示 BAD 被 OK 围住）；
#   4) 到类心距离的分位对照（min/median/max/fmean），不做聚类/LDA/判别模型。
# 只记现象，不下线性可分结论；n=20 小样本，不估 AUROC/精度。
# 口径：题级水平均值=题内 vp 线索全体 fmean；零 vp/非有限 None 单列 excluded；UNJ 不并入 BAD。
# 标准化：三轴用全样本 mean/std 做 z-score（std=0 置 1），距离在标准化空间计算。
# 马氏距离：n 小（BAD 4-6）全协方差近奇异，本轮不做全协方差马氏，仅用标准化欧氏（对角正则）。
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


def zscore_all(bad, ok):
    """三轴全样本 z-score；返回 [(qid, zvec)] 两个组。"""
    raw = {c: {} for c in CLUES}
    for grp in (bad, ok):
        for m in grp:
            for c in CLUES:
                raw[c][m["qid"]] = m["means"][c]
    zmap = {}
    for c in CLUES:
        xs = list(raw[c].values())
        mu = statistics.fmean(xs) if xs else 0.0
        sd = statistics.pstdev(xs) if len(xs) > 1 else 0.0
        if not is_num(sd) or sd == 0:
            sd = 1.0
        zmap[c] = {qid: (v - mu) / sd for qid, v in raw[c].items()}

    def vec(m):
        return [zmap[c][m["qid"]] for c in CLUES]

    B = [(m["qid"], vec(m)) for m in bad]
    O = [(m["qid"], vec(m)) for m in ok]
    return B, O


def dist(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(len(a))))


def mean(vals):
    return statistics.fmean(vals) if vals else None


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


def centroid(P):
    n = len(P)
    return [mean([p[1][i] for p in P]) for i in range(len(CLUES))]


def analyze(bad, ok):
    B, O = zscore_all(bad, ok)
    res = {"BAD_n": len(B), "OK_n": len(O)}
    if len(B) < 1 or len(O) < 1:
        return res

    cb, co = centroid(B), centroid(O)
    res["centroid_distance"] = round(dist(cb, co), 4)

    # 到类心距离
    def to_centroid(P, c):
        return [round(dist(p[1], c), 4) for p in P]

    b_to_okc = to_centroid(B, co)
    o_to_okc = to_centroid(O, co)
    o_to_bc = to_centroid(O, cb)
    b_to_bc = to_centroid(B, cb)

    def stat(vals):
        return {
            "mean": round(mean(vals), 4),
            "min": round(min(vals), 4),
            "q25": round(quant(vals, 0.25), 4),
            "median": round(quant(vals, 0.5), 4),
            "q75": round(quant(vals, 0.75), 4),
            "max": round(max(vals), 4),
        }

    res["dist_to_OK_centroid"] = {"BAD": stat(b_to_okc), "OK": stat(o_to_okc)}
    res["dist_to_BAD_centroid"] = {"OK": stat(o_to_bc), "BAD": stat(b_to_bc)}
    res["ratio_BAD_to_OKcenter_over_OK_to_OKcenter"] = round(mean(b_to_okc) / mean(o_to_okc), 4)
    res["ratio_OK_to_BADcenter_over_BAD_to_BADcenter"] = round(mean(o_to_bc) / mean(b_to_bc), 4)

    # 最近邻（三维，排除同点）
    def nn(p, P):
        d = min((dist(p[1], q[1]), q[0]) for q in P if q[0] != p[0])
        return d[0], d[1]

    bo = [nn(p, O) for p in B]
    oo = [nn(p, O) for p in O]
    res["nn_BAD_to_OK"] = [
        {"qid": p[0], "nearest_OK": n, "dist": round(d, 4)} for p, (d, n) in zip(B, bo)
    ]
    res["nn_OK_to_OK"] = [
        {"qid": p[0], "nearest_OK": n, "dist": round(d, 4)} for p, (d, n) in zip(O, oo)
    ]
    res["nn_BAD_to_OK_mean"] = round(mean([d for d, _ in bo]), 4)
    res["nn_OK_to_OK_mean"] = round(mean([d for d, _ in oo]), 4)
    res["nn_ratio_3d"] = round(mean([d for d, _ in bo]) / mean([d for d, _ in oo]), 4)

    # BAD 点到 OK 心距离排名，标记离 OK 心最近/最远的 BAD
    b_rank = sorted(zip(b_to_okc, [p[0] for p in B]))
    res["BAD_nearest_to_OKcenter"] = {"qid": b_rank[0][1], "dist": round(b_rank[0][0], 4)}
    res["BAD_farthest_from_OKcenter"] = {"qid": b_rank[-1][1], "dist": round(b_rank[-1][0], 4)}
    return res


def run():
    out = {"carriers": {}}
    for carrier, fname in IN_FILES.items():
        qs = load_q(fname)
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
    with open(os.path.join(here, "p881_three_d_space_distances.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    for c, cv in res["carriers"].items():
        for cal, cd in cv["calibers"].items():
            print(f"== {c} {cal} {cd['label_key']} BAD={cd['BAD_n']} OK={cd['OK_n']} excl={len(cd['excluded'])}")
            if "centroid_distance" in cd:
                print(f"   centroid_d={cd['centroid_distance']} nn_ratio_3d={cd['nn_ratio_3d']} "
                      f"nn_BAD_OK={cd['nn_BAD_to_OK_mean']} nn_OK_OK={cd['nn_OK_to_OK_mean']}")
                print(f"   ratio_BAD/OKcenter={cd['ratio_BAD_to_OKcenter_over_OK_to_OKcenter']} "
                      f"ratio_OK/BADcenter={cd['ratio_OK_to_BADcenter_over_BAD_to_BADcenter']}")
