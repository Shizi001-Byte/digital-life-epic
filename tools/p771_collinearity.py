#!/usr/bin/env python3
# p771: 对着判决机制②（6特征高度共线、有效维度不足2）做本地静态复算
# 纯静态，不加载模型，不调 API
# 输入: p762_value_points.jsonl (v4 干净配对, 20 条)
# 输出: p771_collinearity.json (三特征 Pearson/Spearman、PCA 方差占比、top1_is_digit 分布)
import json, os
import numpy as np
from scipy import stats

BASE = os.path.dirname(os.path.abspath(__file__))
VDIR = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

rows = [json.loads(l) for l in open(os.path.join(VDIR, "p762_value_points.jsonl")) if l.strip()]
FEATS = ["ent", "top1_p", "digit_lp_mean"]

def dedup_vps(vps):
    seen, out = set(), []
    for v in vps:
        k = (v["line"], v["tok"])
        if k in seen:
            continue
        seen.add(k)
        out.append(v)
    return out

def collect(rows, dedup=True):
    recs = []
    for r in rows:
        vps = dedup_vps(r["vp"]) if dedup else r["vp"]
        for v in vps:
            recs.append({"qid": r["qid"], "label": r["label"],
                         **{f: v[f] for f in FEATS},
                         "top1_is_digit": v["top1_is_digit"]})
    return recs

def corr_block(recs):
    X = np.array([[r[f] for f in FEATS] for r in recs], dtype=float)
    pear, spear = {}, {}
    for i, fi in enumerate(FEATS):
        for j, fj in enumerate(FEATS):
            if j <= i:
                continue
            p = stats.pearsonr(X[:, i], X[:, j])[0]
            s = stats.spearmanr(X[:, i], X[:, j])[0]
            pear[f"{fi}~{fj}"] = round(float(p), 4)
            spear[f"{fi}~{fj}"] = round(float(s), 4)
    # PCA on standardized X
    Z = (X - X.mean(axis=0)) / X.std(axis=0, ddof=0)
    cov = np.cov(Z, rowvar=False, ddof=0)
    eigvals, eigvecs = np.linalg.eigh(cov)
    eigvals = np.sort(eigvals)[::-1]
    var = eigvals / eigvals.sum()
    cum = np.cumsum(var)
    n90 = int(np.searchsorted(cum, 0.9) + 1)
    pca = {
        "eigvals": [round(float(e), 4) for e in eigvals],
        "var_ratio": [round(float(v), 4) for v in var],
        "cum_ratio": [round(float(c), 4) for c in cum],
        "n_comp_for_90pct": n90,
        "first_pc_ratio": round(float(var[0]), 4),
    }
    return {"pearson": pear, "spearman": spear, "pca": pca, "n_vp": len(recs)}

def digit_dist(recs):
    t = sum(1 for r in recs if r["top1_is_digit"])
    f = len(recs) - t
    return {"true": t, "false": f, "true_ratio": round(t / len(recs), 4) if recs else None}

result = {}
for tag, dd in [("raw", False), ("dedup", True)]:
    recs = collect(rows, dedup=dd)
    result[tag] = {"corr": corr_block(recs), "top1_is_digit": digit_dist(recs)}
    # 按对错分组（去重后，小样本仅供参考）
    by = {}
    for lab in ["OK", "BAD"]:
        sub = [r for r in recs if r["label"] == lab]
        if len(sub) >= 3:
            by[lab] = corr_block(sub)
    result[tag]["by_label"] = by

with open(os.path.join(BASE, "p771_collinearity.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 打印
for tag in ["raw", "dedup"]:
    b = result[tag]
    print(f"\n=== {tag}  n_vp={b['corr']['n_vp']} ===")
    print("Pearson:", b["corr"]["pearson"])
    print("Spearman:", b["corr"]["spearman"])
    print("PCA:", b["corr"]["pca"])
    print("top1_is_digit:", b["top1_is_digit"])
    for lab, blk in b["by_label"].items():
        print(f"  -- {lab} n={blk['n_vp']} Pearson:", blk["pearson"], "PCA 90%成分:", blk["pca"]["n_comp_for_90pct"])
print("\nwritten:", os.path.join(BASE, "p771_collinearity.json"))
