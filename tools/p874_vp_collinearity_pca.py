#!/usr/bin/env python3
# p874_vp_collinearity_pca.py
# 874 轮：vp 连续字段相关矩阵 + PCA 有效维度静态台账（纯代码侧，无 re 调用）。
# 接 871 挂起：ent 与 top1_p Spearman -0.96 强负相关，二者是否共线、有效维度多少，
# 在现有落盘字段上先跑一版相关矩阵 + 协方差特征值分解，呼应判决失败机制③（6 位硬二值化共线性致有效维度<2）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 变量：ent（熵）、top1_p（首 token 概率）、dlp（digit_lp_mean）、logval=log1p(value)（右值量级，单列）。
# 口径限制（不升格结论）：
#   1) ent/dl 口径偏差未修（PIT-1783，待 raw logits 回算），本轮只看落盘字段间共线结构，不判熵值对错。
#   2) value 是右值量级，与不确定性线索不同源，分组单列，不混进线索共线判读。
#   3) n_vp 70/71，vp 级样本；题级分层未做；小样本特征值不稳定。
#   4) 本轮只量共线与有效维度，不判线索判别力（PIT-1769/1771）。
import json, math, os
import numpy as np

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p874_vp_collinearity_pca.json")


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def num_finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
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
    ma = sum(a) / n
    mb = sum(b) / n
    cov = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    va = math.sqrt(sum((x - ma) ** 2 for x in a))
    vb = math.sqrt(sum((x - mb) ** 2 for x in b))
    if va == 0 or vb == 0:
        return None
    return cov / (va * vb)


def spearman(x, y):
    return pearson(rank(x), rank(y))


def zscore(vals):
    n = len(vals)
    if n == 0:
        return []
    m = sum(vals) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in vals) / (n - 1)) if n > 1 else 0.0
    if sd == 0:
        return [0.0] * n
    return [(x - m) / sd for x in vals]


def pca(matrix):
    # matrix: list[list]，每行一个样本，每列一个变量；返回降序特征值/占比/累计/参与比
    X = np.asarray(matrix, dtype=float)
    if X.ndim != 2 or X.shape[0] < 2 or X.shape[1] < 1:
        return None
    corr = np.corrcoef(X, rowvar=False)
    if corr.ndim == 0:
        corr = np.array([[1.0]])
    evals, _ = np.linalg.eigh(corr)
    evals = np.sort(evals)[::-1]
    evals = [max(float(e), 0.0) for e in evals]
    total = sum(evals)
    if total <= 0:
        return {"eigenvalues": [], "variance_ratio": [], "cum_ratio": [], "participation_ratio": None}
    ratio = [e / total for e in evals]
    cum = []
    s = 0.0
    for r in ratio:
        s += r
        cum.append(s)
    pr = (total ** 2) / sum(e * e for e in evals)  # participation ratio 有效维度
    return {
        "eigenvalues": [round(e, 4) for e in evals],
        "variance_ratio": [round(r, 4) for r in ratio],
        "cum_ratio": [round(c, 4) for c in cum],
        "participation_ratio": round(pr, 4),
        "n_vars": len(evals),
    }


def collect(rows):
    ent, tp, dlp, logval = [], [], [], []
    skipped = 0
    for r in rows:
        for v in r.get("vp", []):
            e, t, d, x = v.get("ent"), v.get("top1_p"), v.get("digit_lp_mean"), v.get("value")
            if not (num_finite(e) and num_finite(t) and num_finite(d) and num_finite(x)):
                skipped += 1
                continue
            ent.append(e); tp.append(t); dlp.append(d)
            logval.append(math.log1p(x))
    return {"ent": ent, "top1_p": tp, "dlp": dlp, "logval": logval}, skipped


def corr_matrix(names, data):
    n = len(names)
    out = {}
    for i, ni in enumerate(names):
        out[ni] = {}
        for j, nj in enumerate(names):
            if i == j:
                out[ni][nj] = 1.0
            else:
                p = pearson(data[ni], data[nj])
                s = spearman(data[ni], data[nj])
                out[ni][nj] = {
                    "pearson": round(p, 4) if p is not None else None,
                    "spearman": round(s, 4) if s is not None else None,
                }
    return out


def audit(rows, tag):
    data, skipped = collect(rows)
    names = ["ent", "top1_p", "dlp", "logval"]
    clue_names = ["ent", "top1_p", "dlp"]
    corr = corr_matrix(names, data)
    # 线索组两两 |pearson| 均值与最高相关对
    pair_abs = []
    for i in range(len(clue_names)):
        for j in range(i + 1, len(clue_names)):
            a, b = clue_names[i], clue_names[j]
            p = corr[a][b]["pearson"]
            if p is not None:
                pair_abs.append([a, b, p, abs(p)])
    pair_abs.sort(key=lambda z: -z[3])
    clue_mean_abs = round(sum(z[3] for z in pair_abs) / len(pair_abs), 4) if pair_abs else None
    # PCA：线索组 / 全变量组
    clue_mat = [zscore(data[k]) for k in clue_names]
    clue_mat = [list(x) for x in zip(*clue_mat)]
    all_mat = [zscore(data[k]) for k in names]
    all_mat = [list(x) for x in zip(*all_mat)]
    pca_clue = pca(clue_mat)
    pca_all = pca(all_mat)
    # 最高相关对（全变量）
    all_pairs = []
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            p = corr[a][b]["pearson"]
            if p is not None:
                all_pairs.append([a, b, p, abs(p)])
    all_pairs.sort(key=lambda z: -z[3])
    return {
        "carrier": tag,
        "n_vp": len(data["ent"]),
        "skipped_nonfinite": skipped,
        "corr": corr,
        "clue_pair_abs_mean": clue_mean_abs,
        "clue_top_pair": pair_abs[0][:3] if pair_abs else None,
        "all_top_pair": all_pairs[0][:3] if all_pairs else None,
        "pca_clue": pca_clue,
        "pca_all": pca_all,
    }


def main():
    r761 = load(F761)
    r762 = load(F762)
    res = {
        "caliber": {
            "note": "ent/dl 口径偏差未修(PIT-1783)，只看落盘字段间共线结构；value 量级单列；不判判别力",
            "variables": ["ent", "top1_p", "dlp=digit_lp_mean", "logval=log1p(value)"],
            "pca_method": "z-score 标准化后相关矩阵 eigh 特征值分解；参与比=(Σλ)^2/Σλ^2",
        },
        "v3_p761": audit(r761, "v3"),
        "v4_p762": audit(r762, "v4"),
    }
    with open(OUT, "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    print("written", OUT)
    for tag, k in [("v3", "v3_p761"), ("v4", "v4_p762")]:
        a = res[k]
        print(tag, "n_vp", a["n_vp"], "clue_pr", a["pca_clue"]["participation_ratio"],
              "clue_top1", a["pca_clue"]["variance_ratio"][0] if a["pca_clue"]["eigenvalues"] else None,
              "all_pr", a["pca_all"]["participation_ratio"])


if __name__ == "__main__":
    main()
