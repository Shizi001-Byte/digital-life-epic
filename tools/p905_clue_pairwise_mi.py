#!/usr/bin/env python3
# p905_clue_pairwise_mi.py
# 905 轮：三线索二值化两两互信息（bits）与 phi 共线静态普查（纯代码侧，无 re 调用）。
# 背景：判决③失败机制之二是“6 位硬二值化后共线性导致有效维度不足 2”。874 已在连续层算过
#       相关矩阵与 PCA 有效维度；本轮补离散口径：把每个线索按中位数二值化，算两两互信息
#       （bits）与 phi 相关，作为退路触发条件“位互信息 <0.05bit / 6 位结构无效”的预备
#       读数。本样本只有 3 线索（ent/top1_p/digit_lp_mean），不是 6 位，口径留待扩池复用。
# 口径：
#   两层：pointlevel（混合单点，vp 内有限值）；qlevel（每题 vp 内有限值均值，每题一值）。
#   二值化：
#     med  cut = 全样本该线索中位数，x > median -> 1，否则 0（等于中位记 0）。
#     within cut = 题内中位数切（仅 pointlevel 有意义；题级层每题一值，不做题内切）。
#   互信息：2x2 列联 n11/n10/n01/n00；MI = sum p_ij log2(p_ij/(p_i.p.j))；
#           MI_norm = MI / min(Hx, Hy)；phi = (n11 n00 - n10 n01)/sqrt(n1. n0. n.1 n.0)。
#   本层量的是线索间冗余结构，与 BAD/OK 标签判别无关，不分组、不扫阈值。
# 边界：同题多点不独立，单点层 MI 只作量级；n=20；历史数据不重跑；raw logits 未落盘不可回算。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
CLUES = ["ent", "top1_p", "digit_lp_mean"]
PAIRS = [("ent", "top1_p"), ("ent", "digit_lp_mean"), ("top1_p", "digit_lp_mean")]


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and not math.isnan(x) and not math.isinf(x)


def collect_points(rows):
    """返回 {clue: [(qid, x)]} 混合单点。"""
    out = {c: [] for c in CLUES}
    for r in rows:
        for c in CLUES:
            for v in r.get("vp", []):
                x = v.get(c)
                if finite(x):
                    out[c].append((r["qid"], x))
    return out


def collect_qlevel(rows):
    """返回 {clue: [题级均值, ...]}；每题 vp 内有限值均值，vp 空/全非有限跳过。"""
    out = {c: [] for c in CLUES}
    for r in rows:
        vp = r.get("vp", [])
        for c in CLUES:
            vals = [v[c] for v in vp if finite(v.get(c))]
            if vals:
                out[c].append(statistics.mean(vals))
    return out


def median_cut(vals, med):
    return [1 if x > med else 0 for x in vals]


def within_cut(points):
    """题内中位数切：返回 {clue: [b0/1,...]}，顺序与 points 对齐。"""
    by_q = {}
    for c in CLUES:
        by_q[c] = {}
        for qid, x in points[c]:
            by_q[c].setdefault(qid, []).append(x)
    out = {}
    for c in CLUES:
        med = {q: statistics.median(vs) for q, vs in by_q[c].items()}
        out[c] = [1 if x > med[qid] else 0 for qid, x in points[c]]
    return out


def mutual_info(bx, by):
    n = len(bx)
    if n < 4:
        return None
    n11 = sum(1 for a, b in zip(bx, by) if a == 1 and b == 1)
    n10 = sum(1 for a, b in zip(bx, by) if a == 1 and b == 0)
    n01 = sum(1 for a, b in zip(bx, by) if a == 0 and b == 1)
    n00 = sum(1 for a, b in zip(bx, by) if a == 0 and b == 0)
    n1 = n11 + n10
    n0 = n01 + n00
    m1 = n11 + n01
    m0 = n10 + n00
    MI = 0.0
    cells = ((n11, 1, 1), (n10, 1, 0), (n01, 0, 1), (n00, 0, 0))
    for cnt, a, b in cells:
        if cnt == 0:
            continue
        p = cnt / n
        pa = (n1 if a == 1 else n0) / n
        pb = (m1 if b == 1 else m0) / n
        MI += p * math.log2(p / (pa * pb))
    hx = -(n1 / n) * math.log2(n1 / n) if 0 < n1 < n else 0.0
    hx -= (n0 / n) * math.log2(n0 / n) if 0 < n0 < n else 0.0
    hy = -(m1 / n) * math.log2(m1 / n) if 0 < m1 < n else 0.0
    hy -= (m0 / n) * math.log2(m0 / n) if 0 < m0 < n else 0.0
    denom = min(hx, hy)
    mi_norm = MI / denom if denom > 1e-12 else None
    phi = 0.0
    prod = n1 * n0 * m1 * m0
    if prod > 0:
        phi = (n11 * n00 - n10 * n01) / math.sqrt(prod)
    return {"n": n, "n11": n11, "n10": n10, "n01": n01, "n00": n00,
            "MI_bits": MI, "MI_norm": mi_norm, "phi": phi}


def report_pairs(binx, biny, layer, cut):
    res = {}
    for a, b in PAIRS:
        r = mutual_info(binx[a], biny[b])
        res["%s~%s" % (a, b)] = {"layer": layer, "cut": cut, **r} if r else None
    return res


def main():
    rows61, rows62 = load(F761), load(F762)
    report = {}
    for tag, rows in (("p761", rows61), ("p762", rows62)):
        pts = collect_points(rows)
        qlv = collect_qlevel(rows)
        # 全样本中位数切（两层）
        pts_cut, qlv_cut = {}, {}
        for c in CLUES:
            med_p = statistics.median(x for _, x in pts[c])
            pts_cut[c] = median_cut([x for _, x in pts[c]], med_p)
            med_q = statistics.median(qlv[c])
            qlv_cut[c] = median_cut(qlv[c], med_q)
        # 题内中位数切（仅单点层）
        pts_w = within_cut(pts)
        report[tag] = {
            "pointlevel_med": report_pairs(pts_cut, pts_cut, "pointlevel", "median"),
            "pointlevel_within": report_pairs(pts_w, pts_w, "pointlevel", "within_q"),
            "qlevel_med": report_pairs(qlv_cut, qlv_cut, "qlevel", "median"),
        }
    out = os.path.join(REPORTS, "p905_clue_pairwise_mi.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        for layer in ("pointlevel_med", "pointlevel_within", "qlevel_med"):
            for pair, r in report[tag][layer].items():
                if r is None:
                    print(tag, layer, pair, "n<4")
                    continue
                print(tag, layer, pair, "n", r["n"],
                      "MI", round(r["MI_bits"], 4),
                      "MI_n", None if r["MI_norm"] is None else round(r["MI_norm"], 3),
                      "phi", round(r["phi"], 3))


if __name__ == "__main__":
    main()
