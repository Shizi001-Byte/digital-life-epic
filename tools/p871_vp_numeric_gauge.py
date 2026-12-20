#!/usr/bin/env python3
# p871_vp_numeric_gauge.py
# 871 轮：两载体 vp 采集点数值字段量纲区间 + 内部线索一致性静态核查（纯代码侧，无 re 调用）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 上一层 p870 已核字段齐全/类型有限/取值域/布尔/同载体边界；本轮下钻数值量纲与线索方向。
# 硬区间判据：top1_p∈[0,1]；ent≥0；digit_lp_mean≤0（log-prob）；value 有限实数；line/tok 非负整数。
# 一致性观测（不硬判对错，只记方向与分位）：ent 与 top1_p 应负相关；digit 组 dlp 对照；矛盾样本单列。
import json, math, os

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")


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


def is_nonneg_int(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return x >= 0
    return isinstance(x, float) and math.isfinite(x) and x.is_integer() and x >= 0


def rank(vals):
    # 平均秩（纯代码侧），返回秩序列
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


def audit(rows, tag):
    n_vp = 0
    bounds = {
        "top1_p_in_01": 0, "ent_nonneg": 0, "dlp_nonpos": 0,
        "value_finite": 0, "line_nonneg_int": 0, "tok_nonneg_int": 0,
    }
    bad = {k: [] for k in bounds}
    tp, ent, dlp, val, dig = [], [], [], [], []
    digit_dlp, nondigit_dlp = [], []
    contradiction = []  # 低置信(tp<0.5) 且 低熵(ent<0.1) 方向矛盾样本
    for r in rows:
        qid = r["qid"]
        for idx, v in enumerate(r.get("vp", [])):
            n_vp += 1
            t = v["top1_p"]; e = v["ent"]; d = v["digit_lp_mean"]
            x = v["value"]; ln = v["line"]; tk = v["tok"]; dg = v["top1_is_digit"]
            if num_finite(t) and 0 <= t <= 1:
                bounds["top1_p_in_01"] += 1
            else:
                bad["top1_p_in_01"].append([qid, idx, t])
            if num_finite(e) and e >= 0:
                bounds["ent_nonneg"] += 1
            else:
                bad["ent_nonneg"].append([qid, idx, e])
            if num_finite(d) and d <= 0:
                bounds["dlp_nonpos"] += 1
            else:
                bad["dlp_nonpos"].append([qid, idx, d])
            if num_finite(x):
                bounds["value_finite"] += 1
            else:
                bad["value_finite"].append([qid, idx, x])
            if is_nonneg_int(ln):
                bounds["line_nonneg_int"] += 1
            else:
                bad["line_nonneg_int"].append([qid, idx, ln])
            if is_nonneg_int(tk):
                bounds["tok_nonneg_int"] += 1
            else:
                bad["tok_nonneg_int"].append([qid, idx, tk])
            tp.append(t); ent.append(e); dlp.append(d); val.append(x); dig.append(bool(dg))
            if dg:
                digit_dlp.append(d)
            else:
                nondigit_dlp.append(d)
            if num_finite(t) and num_finite(e) and t < 0.5 and e < 0.1:
                contradiction.append([qid, idx, t, e])
    # 分位组熵对照
    hi_conf = [ent[i] for i in range(n_vp) if tp[i] > 0.9]
    lo_conf = [ent[i] for i in range(n_vp) if tp[i] < 0.5]
    sp = spearman(tp, ent)
    res = {
        "carrier": tag,
        "n_vp": n_vp,
        "bounds": bounds,
        "bad": {k: v for k, v in bad.items()},
        "ent_vs_top1p_spearman": round(sp, 4) if sp is not None else None,
        "hi_conf_tp>0.9_n": len(hi_conf),
        "hi_conf_ent_mean": round(sum(hi_conf) / len(hi_conf), 4) if hi_conf else None,
        "lo_conf_tp<0.5_n": len(lo_conf),
        "lo_conf_ent_mean": round(sum(lo_conf) / len(lo_conf), 4) if lo_conf else None,
        "top1_is_digit_true": sum(1 for x in dig if x),
        "digit_dlp_mean": round(sum(digit_dlp) / len(digit_dlp), 4) if digit_dlp else None,
        "digit_n": len(digit_dlp),
        "nondigit_dlp_mean": round(sum(nondigit_dlp) / len(nondigit_dlp), 4) if nondigit_dlp else None,
        "nondigit_n": len(nondigit_dlp),
        "contradiction_lowconf_lowent": contradiction,
        "tp_min": round(min(tp), 4), "tp_max": round(max(tp), 4),
        "ent_min": round(min(ent), 4), "ent_max": round(max(ent), 4),
        "dlp_min": round(min(dlp), 4), "dlp_max": round(max(dlp), 4),
        "value_min": round(min(val), 4), "value_max": round(max(val), 4),
    }
    return res


def main():
    r761 = load(F761)
    r762 = load(F762)
    out = {
        "p761": audit(r761, "v3"),
        "p762": audit(r762, "v4"),
        "note": "量纲区间为硬判据；dlp 方向对照与矛盾样本为观测分层，不升格为对错结论。n=20 道链。",
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p871_vp_numeric_gauge.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
