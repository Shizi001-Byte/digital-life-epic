# p920 题内 PCA 有效维度静态普查（题级 + 混合对照两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制③「6 位硬二值化后共线性导致有效维度不足 2」。
#   874 已在混合层做相关矩阵 + PCA（首 PC 0.84-0.85、第二 PC 0.23-0.24，有效维度≈2）；
#   886 做 pooled/between/within 三层相关；919 做题内配对 Spearman 逐题稳定性（题内共线
#   方向一致率 BAD 100%、OK 92.3-100%）。本轮换特征值口径：逐题对题内三线索协方差矩阵
#   做特征值分解，量化每题自身压在几条独立轴上（第一/第二主成分解释方差比），按 BAD/OK 分组。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三槽都有限才纳入该点；题内 z-score（sd<=1e-12 记 0）。
#   样本协方差（除以 n-1）；eigh 对称分解，负特征值截断到 0；降序 lambda1>=lambda2>=lambda3。
#   解释方差比 r1/r2/r3；累计 r12 = r1+r2；特征值和 <=1e-12 全记 None。
#   题级：每题 n>=3 个有限对齐点才出题内 PCA；按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d
#     （pooled sd，nB<2 或 nO<2 记 None），指标含 r1/r2/r12/r3。
#   混合对照层：每题先标准化后混合（消除题间水平差），再算 pooled 协方差特征值。
#   跨载体按 qid 配对题级 r1 数值相等数。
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
    # mat: n x k 已中心化前的有限矩阵；逐列 z-score，sd<=1e-12 记 0
    arr = np.asarray(mat, dtype=float)
    mu = arr.mean(axis=0)
    sd = arr.std(axis=0, ddof=0)
    sd[sd <= EPS] = 0.0
    z = np.zeros_like(arr)
    for j in range(arr.shape[1]):
        if sd[j] > 0:
            z[:, j] = (arr[:, j] - mu[j]) / sd[j]
    return z


def pca_eig(mat):
    # mat: n x k 有限；返回降序特征值列表；退化记 None
    n = len(mat)
    if n < 3:
        return None
    z = zscore_rows(mat)
    k = z.shape[1]
    if n - 1 < 1:
        return None
    cov = (z.T @ z) / (n - 1)
    cov = (cov + cov.T) / 2.0
    ev = np.linalg.eigvalsh(cov)
    ev = np.sort(ev)[::-1]
    ev = np.clip(ev, 0.0, None)
    tot = ev.sum()
    if tot <= EPS:
        return None
    ratios = [float(v / tot) for v in ev]
    # 补齐到 k 个
    while len(ratios) < k:
        ratios.append(0.0)
    return {"ev": [float(v) for v in ev], "r": ratios}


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


METRICS = ["r1", "r2", "r12", "r3"]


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


def analyze(rows):
    qrecs = build_qrecs(rows)
    out = {"n_q": len(qrecs), "per_q": [], "group": None, "pooled": None}
    by_metric = {m: {1: [], 0: []} for m in METRICS}
    pooled_mat = []
    for q in qrecs:
        pca = pca_eig(q["mat"]) if len(q["mat"]) >= 3 else None
        if pca is None:
            out["per_q"].append({"qid": q["qid"], "label": q["label"], "n": len(q["mat"]),
                                 "r1": None, "r2": None, "r3": None, "r12": None, "ev": None})
            continue
        r = pca["r"]
        rec = {"qid": q["qid"], "label": q["label"], "n": len(q["mat"]),
               "r1": r[0], "r2": r[1], "r3": r[2], "r12": r[0] + r[1],
               "ev": pca["ev"]}
        out["per_q"].append(rec)
        for m in METRICS:
            by_metric[m][q["label"]].append(rec[m])
        pooled_mat.extend(zscore_rows(q["mat"]).tolist())
    out["group"] = group_stats(by_metric)
    if len(pooled_mat) >= 3:
        p = pca_eig(pooled_mat)
        out["pooled"] = p
    return out


def main():
    result = {"carriers": {}}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        result["carriers"][tag] = analyze(rows)
    # 跨载体配对：按 qid 比对题级 r1 数值相等
    cross = {"paired": 0, "equal": 0}
    p1 = {x["qid"]: x for x in result["carriers"]["p761"]["per_q"]}
    p2 = {x["qid"]: x for x in result["carriers"]["p762"]["per_q"]}
    for qid in p1:
        if qid in p2 and p1[qid].get("r1") is not None and p2[qid].get("r1") is not None:
            cross["paired"] += 1
            if abs(p1[qid]["r1"] - p2[qid]["r1"]) <= EPS:
                cross["equal"] += 1
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p920_withinq_pca_dims.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    for tag in FILES:
        print(tag, "group r1", result["carriers"][tag]["group"]["r1"])
        print(tag, "group r12", result["carriers"][tag]["group"]["r12"])
        print(tag, "pooled", result["carriers"][tag]["pooled"])
    print("cross", cross)


if __name__ == "__main__":
    main()
