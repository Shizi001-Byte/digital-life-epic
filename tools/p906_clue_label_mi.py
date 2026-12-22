#!/usr/bin/env python3
# p906_clue_label_mi.py
# 906 轮：三线索二值化 vs BAD/OK 标签的离散互信息（bits）与 phi 静态普查（纯代码侧，无 re 调用）。
# 背景：903/904 已在连续秩口径算过题级/单点 AUROC，905 算的是线索两两冗余 MI。本轮补离散口径：
#       每个线索按中位数二值化后，与 v4_label(BAD=1/OK=0) 算 2x2 互信息与 phi，作为线索-标签判别力
#       的离散侧读数，与 AUROC 互证。退路触发条件“位互信息 <0.05bit”指位间冗余，本层是线索-标签，
#       口径预备，不外推。
# 口径：
#   两层：pointlevel（混合单点，vp 内有限值）；qlevel（每题 vp 内有限值均值，每题一值）。
#   标签：v4_label，BAD->1，OK->0，UNJ/None/缺 不并入。
#   二值化：med cut = 全样本该线索中位数，x>median ->1，否则 0（等于中位记 0）；
#           within cut = 题内中位数切（仅 pointlevel 有意义）。
#   互信息：2x2 列联 n11/n10/n01/n00（线索高=1 且 BAD=1 为 n11）；MI=Σ p_ij log2(p_ij/(p_i.p.j))；
#           MI_norm=MI/min(Hx,Hy)；phi=(n11 n00-n10 n01)/sqrt(n1. n0. n.1 n.0)。
#   方向：phi>0 表示线索偏高与 BAD 同向；phi<0 表示线索偏高与 BAD 反向。
# 边界：同题多点不独立，单点层 MI 只作量级；题级 BAD 仅 5 道；n=20；历史数据不重跑；raw logits 未落盘。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
CLUES = ["ent", "top1_p", "digit_lp_mean"]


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


def label_bin(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def collect_points(rows):
    """返回 {clue: [(qid, y, x)]}；y 为标签二值，非 BAD/OK 跳过。"""
    out = {c: [] for c in CLUES}
    for r in rows:
        y = label_bin(r.get("v4_label"))
        if y is None:
            continue
        for c in CLUES:
            for v in r.get("vp", []):
                x = v.get(c)
                if finite(x):
                    out[c].append((r["qid"], y, x))
    return out


def collect_qlevel(rows):
    """返回 {clue: [(qid, y, mean)]}；vp 空/全非有限跳过。"""
    out = {c: [] for c in CLUES}
    for r in rows:
        y = label_bin(r.get("v4_label"))
        if y is None:
            continue
        vp = r.get("vp", [])
        for c in CLUES:
            vals = [v[c] for v in vp if finite(v.get(c))]
            if vals:
                out[c].append((r["qid"], y, statistics.mean(vals)))
    return out


def median_cut(vals, med):
    return [1 if x > med else 0 for x in vals]


def within_cut(points):
    """题内中位数切：返回 {clue: [b0/1,...]}，顺序与 points 对齐。"""
    by_q = {c: {} for c in CLUES}
    for c in CLUES:
        for qid, _y, x in points[c]:
            by_q[c].setdefault(qid, []).append(x)
    med = {c: {q: statistics.median(vs) for q, vs in by_q[c].items()} for c in CLUES}
    out = {}
    for c in CLUES:
        out[c] = [1 if x > med[c][qid] else 0 for qid, _y, x in points[c]]
    return out


def mutual_info(b_clue, b_label):
    n = len(b_clue)
    if n < 4:
        return None
    n11 = sum(1 for a, b in zip(b_clue, b_label) if a == 1 and b == 1)
    n10 = sum(1 for a, b in zip(b_clue, b_label) if a == 1 and b == 0)
    n01 = sum(1 for a, b in zip(b_clue, b_label) if a == 0 and b == 1)
    n00 = sum(1 for a, b in zip(b_clue, b_label) if a == 0 and b == 0)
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
    return {"n": n, "n_BAD": m1, "n_OK": m0,
            "n11": n11, "n10": n10, "n01": n01, "n00": n00,
            "MI_bits": MI, "MI_norm": mi_norm, "phi": phi}


def report_clues(clue_bin, labels, layer, cut):
    res = {}
    for c in CLUES:
        r = mutual_info(clue_bin[c], labels)
        res[c] = {"layer": layer, "cut": cut, **r} if r else None
    return res


def main():
    rows61, rows62 = load(F761), load(F762)
    report = {}
    for tag, rows in (("p761", rows61), ("p762", rows62)):
        pts = collect_points(rows)
        qlv = collect_qlevel(rows)
        pts_cut, qlv_cut = {}, {}
        for c in CLUES:
            med_p = statistics.median(x for _, _y, x in pts[c])
            pts_cut[c] = median_cut([x for _, _y, x in pts[c]], med_p)
            med_q = statistics.median(x for _, _y, x in qlv[c])
            qlv_cut[c] = median_cut([x for _, _y, x in qlv[c]], med_q)
        pts_w = within_cut(pts)
        pts_y = [y for _, y, _ in pts[CLUES[0]]]
        qlv_y = [y for _, y, _ in qlv[CLUES[0]]]
        report[tag] = {
            "pointlevel_med": report_clues(pts_cut, pts_y, "pointlevel", "median"),
            "pointlevel_within": report_clues(pts_w, pts_y, "pointlevel", "within_q"),
            "qlevel_med": report_clues(qlv_cut, qlv_y, "qlevel", "median"),
        }
    out = os.path.join(REPORTS, "p906_clue_label_mi.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        for layer in ("pointlevel_med", "pointlevel_within", "qlevel_med"):
            for c, r in report[tag][layer].items():
                if r is None:
                    print(tag, layer, c, "n<4")
                    continue
                print(tag, layer, c, "n", r["n"], "BAD", r["n_BAD"], "OK", r["n_OK"],
                      "MI", round(r["MI_bits"], 4),
                      "MI_n", None if r["MI_norm"] is None else round(r["MI_norm"], 3),
                      "phi", round(r["phi"], 3))


if __name__ == "__main__":
    main()
