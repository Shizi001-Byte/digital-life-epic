# p921 题内三维向量轨迹几何静态普查（题级 + 相邻步两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性」、机制③「有效维度不足 2」。
#   882 做题内标量离散度；917 做题内相邻步标量差分（各线索 mean_step/max_jump/...）；
#   918 做题内步间三维向量余弦相似度；919 做题内配对 Spearman；920 做题内 PCA 有效维度。
#   本轮补向量层轨迹几何：把每题三线索 z 向量序列看作一条折线，量折线总长、首尾直线位移、
#   曲折度（总长/直线）、步距均值与最大步距，按 BAD/OK 分组，看链内轨迹是来回摆动还是近似平移。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三槽都有限才纳入该点；题内 z-score（sd<=1e-12 记 0）。
#   相邻步距离 d[i]=||z[i+1]-z[i]||；path_len=Σ d[i]；straight=||z[last]-z[first]||；
#   tortuosity=path_len/straight（straight<=1e-12 记 None）；mean_step_dist=mean(d)；
#   max_step_dist=max(d)；题内 n>=2 才出轨迹量（n=1 无相邻步）。
#   题级：每题 n>=2 个有限对齐点；按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d
#     （pooled sd，nB<2 或 nO<2 记 None），指标 path_len/straight/mean_step_dist/
#     max_step_dist/tortuosity。
#   相邻步层：每个相邻步距离归属该步所在题的标签；按组报 n/mean/median。
#   跨载体按 qid 配对题级 mean_step_dist 数值相等数。
# 不扫阈值、不做显著性推断；非有限跳过；题级 n<4 不出组统计；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import os
import statistics

import numpy as np

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
EPS = 1e-12


def load_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def code_label(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def finite_num(x):
    if x is None or isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    if x != x or abs(x) == float("inf"):
        return False
    return True


def zscore_rows(mat):
    arr = np.asarray(mat, dtype=float)
    mu = arr.mean(axis=0)
    sd = arr.std(axis=0, ddof=0)
    sd[sd <= EPS] = 0.0
    z = np.zeros_like(arr)
    for j in range(arr.shape[1]):
        if sd[j] > 0:
            z[:, j] = (arr[:, j] - mu[j]) / sd[j]
    return z


def pooled_sd(xb, xo):
    nb, no = len(xb), len(xo)
    if nb < 2 or no < 2:
        return None
    vb = statistics.variance(xb)
    vo = statistics.variance(xo)
    p = ((nb - 1) * vb + (no - 1) * vo) / (nb + no - 2)
    if p <= 0:
        return None
    return p ** 0.5


METRICS = ["path_len", "straight", "mean_step_dist", "max_step_dist", "tortuosity"]


def group_stats(by_metric):
    out = {}
    for m in METRICS:
        xb = [v for v in by_metric[m][1] if finite_num(v)]
        xo = [v for v in by_metric[m][0] if finite_num(v)]
        g = {"nB": len(xb), "nO": len(xo), "mean_B": None, "mean_O": None,
             "median_B": None, "median_O": None, "mean_diff": None, "cohens_d": None}
        if xb and xo:
            mb, mo = statistics.mean(xb), statistics.mean(xo)
            ps = pooled_sd(xb, xo)
            g["mean_B"] = mb
            g["mean_O"] = mo
            g["median_B"] = statistics.median(xb)
            g["median_O"] = statistics.median(xo)
            g["mean_diff"] = mb - mo
            g["cohens_d"] = None if ps is None else (mb - mo) / ps
        out[m] = g
    return out


def build_qrecs(rows):
    qrecs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        vp = [v for v in r.get("vp", []) if finite_num(v.get("line")) and finite_num(v.get("tok"))]
        vp.sort(key=lambda v: (v["line"], v["tok"]))
        mat = []
        for v in vp:
            vals = [v.get(c) for c in CLUES]
            if all(finite_num(x) for x in vals):
                mat.append(vals)
        qrecs.append({"qid": r["qid"], "label": code, "mat": mat})
    return qrecs


def trajectory(mat):
    z = zscore_rows(mat)
    diffs = [float(np.linalg.norm(z[i + 1] - z[i])) for i in range(len(z) - 1)]
    path_len = sum(diffs)
    straight = float(np.linalg.norm(z[-1] - z[0]))
    tortuosity = None
    if straight > EPS:
        tortuosity = path_len / straight
    return {
        "path_len": path_len,
        "straight": straight,
        "mean_step_dist": statistics.mean(diffs),
        "max_step_dist": max(diffs),
        "tortuosity": tortuosity,
        "step_dists": diffs,
    }


def analyze(rows):
    qrecs = build_qrecs(rows)
    out = {"n_q": len(qrecs), "per_q": [], "group": None, "step_layer": None}
    by_metric = {m: {1: [], 0: []} for m in METRICS}
    step_by_label = {1: [], 0: []}
    for q in qrecs:
        if len(q["mat"]) < 2:
            out["per_q"].append({"qid": q["qid"], "label": q["label"], "n": len(q["mat"]),
                                 "path_len": None, "straight": None, "mean_step_dist": None,
                                 "max_step_dist": None, "tortuosity": None})
            continue
        tr = trajectory(q["mat"])
        rec = {"qid": q["qid"], "label": q["label"], "n": len(q["mat"]),
               "path_len": tr["path_len"], "straight": tr["straight"],
               "mean_step_dist": tr["mean_step_dist"], "max_step_dist": tr["max_step_dist"],
               "tortuosity": tr["tortuosity"]}
        out["per_q"].append(rec)
        for m in METRICS:
            by_metric[m][q["label"]].append(rec[m])
        step_by_label[q["label"]].extend(tr["step_dists"])
    out["group"] = group_stats(by_metric)
    out["step_layer"] = {
        1: {"n": len(step_by_label[1]), "mean": statistics.mean(step_by_label[1]) if step_by_label[1] else None,
            "median": statistics.median(step_by_label[1]) if step_by_label[1] else None},
        0: {"n": len(step_by_label[0]), "mean": statistics.mean(step_by_label[0]) if step_by_label[0] else None,
            "median": statistics.median(step_by_label[0]) if step_by_label[0] else None},
    }
    return out


def main():
    result = {"carriers": {}}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        result["carriers"][tag] = analyze(rows)
    cross = {"paired": 0, "equal": 0}
    p1 = {x["qid"]: x for x in result["carriers"]["p761"]["per_q"]}
    p2 = {x["qid"]: x for x in result["carriers"]["p762"]["per_q"]}
    for qid in p1:
        if qid in p2 and p1[qid].get("mean_step_dist") is not None and p2[qid].get("mean_step_dist") is not None:
            cross["paired"] += 1
            if abs(p1[qid]["mean_step_dist"] - p2[qid]["mean_step_dist"]) <= EPS:
                cross["equal"] += 1
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p921_qpath_tortuosity.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    for tag in FILES:
        g = result["carriers"][tag]["group"]
        print(tag, "group mean_step_dist", g["mean_step_dist"])
        print(tag, "group tortuosity", g["tortuosity"])
        print(tag, "step_layer", result["carriers"][tag]["step_layer"])
    print("cross", cross)


if __name__ == "__main__":
    main()
