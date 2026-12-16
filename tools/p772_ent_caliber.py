#!/usr/bin/env python3
# p772: 收口 771 挂起项——ent 用 ls 近似 log p 的口径偏差、dl~ent 符号方向
# 纯静态，不加载模型，不调 API。raw logits 未落盘，C/H_true 不可本地回算，本轮只做口径定位+结论分级。
# 输入: p762_value_points.jsonl (v4 干净配对, 20 条)
# 输出: p772_ent_caliber.json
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
                         **{f: v[f] for f in FEATS}})
    return recs

def ranges(recs):
    out = {}
    for f in FEATS:
        a = np.array([r[f] for r in recs if r[f] is not None], dtype=float)
        out[f] = {"n": len(a),
                  "min": round(float(a.min()), 4),
                  "median": round(float(np.median(a)), 4),
                  "max": round(float(a.max()), 4),
                  "neg": int((a < 0).sum())}
    return out

def corr_block(recs):
    X = np.array([[r[f] for f in FEATS] for r in recs], dtype=float)
    pear, spear = {}, {}
    for i, fi in enumerate(FEATS):
        for j, fj in enumerate(FEATS):
            if j <= i:
                continue
            pear[f"{fi}~{fj}"] = round(float(stats.pearsonr(X[:, i], X[:, j])[0]), 4)
            spear[f"{fi}~{fj}"] = round(float(stats.spearmanr(X[:, i], X[:, j])[0]), 4)
    return {"pearson": pear, "spearman": spear, "n_vp": len(recs)}

# 口径关系（采集脚本 p762_collect_v4.py 84-92 行）：
#   row = raw logits(V=152064); m=max(row); ls=row-m (<=0)
#   LSE=log sum exp(row); log_p=row-LSE; C=LSE-m >= 0
#   p=softmax(row)            # 概率口径正确
#   ent_script = -sum p*ls = H_true - C      # 标准熵应为 -sum p*log_p = H_true
#   dl_script  = mean(ls_digit) = mean(log_p_digit) + C   # 28 个数字类 token
# 偏差性质：ent_script 比真熵少一个 C；dl_script 比数字真实 logprob 均值多同一个 C。
CALIBER = {
    "source_script": "p762_collect_v4.py 第84-92行",
    "identity": {
        "ls": "row - max(row), <=0",
        "log_p": "row - LSE(row), LSE=log sum exp(row)",
        "C": "LSE(row) - max(row) >= 0, 该步 logits 摊开度常数",
        "ent_script": "-sum p*ls = H_true - C",
        "dl_script": "mean(ls_digit) = mean(log_p_digit) + C",
        "digit_idx_count": 28,
        "digit_idx_ratio": 0.00018,
    },
    "data_limit": "raw logits 未落盘，C 与 H_true 无法本地回算；修正后 ent~dl 符号需扩池重采集",
}

result = {"caliber": CALIBER, "series": {}}
for tag, dd in [("raw", False), ("dedup", True)]:
    recs = collect(rows, dedup=dd)
    result["series"][tag] = {"ranges": ranges(recs), "corr": corr_block(recs)}

# 结论分级（主 Agent 判断，不随脚本自动生成）
result["verdict"] = {
    "keep": [
        "p/top1_p 是正确 softmax 概率，口径无误",
        "ent_script 与 top1_p 同向递减：H_true 与 C 都随 top1_p 递减，ent~top1_p 反向方向保住（实测 Pearson 负、Spearman 负）",
        "PCA 第一主成分主要由 ent~top1_p 强反向支撑，三特征共线大方向成立",
    ],
    "hold": [
        "ent~dl 符号方向不可下结论：两者共享常数 C，相关被 C 污染",
        "ent_script 绝对值不等于标准熵（少 C），不可跨步直接比绝对熵",
        "dl_script 绝对值含 +C 偏移，只可做同批相对排序",
    ],
    "fix_for_resample": [
        "ent = -sum p*(row-LSE(row))",
        "dl = mean(log_p_digit), 不用 ls_digit",
        "落盘附 H_true、C、top1_p 摘要，便于回算复核",
    ],
}

with open(os.path.join(BASE, "p772_ent_caliber.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for tag in ["raw", "dedup"]:
    s = result["series"][tag]
    print(f"=== {tag} n={s['corr']['n_vp']} ===")
    print("ranges:", json.dumps(s["ranges"], ensure_ascii=False))
    print("corr:", json.dumps(s["corr"], ensure_ascii=False))
print("\nwritten:", os.path.join(BASE, "p772_ent_caliber.json"))
