#!/usr/bin/env python3
# p903_qlevel_auroc.py
# 903 轮：题级线索均值作为二分类信号的【判别力普查】（纯代码侧，无 re 调用）。
# 背景：判决②指出模型自报符号与 verbalized confidence 同构，AUROC 0.500-0.561 注定
#       随机；本轮在本地 20 题上复算外部 logits 线索（ent/top1_p/digit_lp_mean）在
#       题级均值层（剥离题内单点）的 AUROC（Mann-Whitney U，并列平均秩）与最优阈值
#       切分 balanced accuracy，直接对照判决 0.500-0.561 区间。
# 口径：
#   每题 fmean[c] = vp 内该线索有限值均值；vp 空/全非有限 → 该题该线索缺失跳过。
#   标签 v4_label：BAD=1 / OK=0；UNJ/None 不进对照。
#   AUROC = U/(nB*nO)，U = BAD 秩和 - nB(nB+1)/2；并列取平均秩；原始方向不强行翻转，
#           同时记 BAD 均值相对 OK 高/低；AUROC<0.5 时 discrimination=1-AUROC 并注反方向。
#   最优阈值：候选 cut 取相邻不同观测值之间；两个方向（>cut 判 BAD / <cut 判 BAD）
#           分别扫 balanced accuracy；报最优 ba、方向、阈值、误分 qid。
# 边界：n=20、纳入 BAD 仅 4 道（q11 vp 缺失），样本极小，只报量级不做显著性推断；
#       不重判标注对错；历史数据不重跑。
import json, os, math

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


def qlevel(rows):
    # 返回 {c: {"BAD": [(qid, val)], "OK": [(qid, val)]}}
    out = {c: {"BAD": [], "OK": []} for c in CLUES}
    for r in rows:
        lab = r.get("v4_label")
        if lab not in ("BAD", "OK"):
            continue
        vp = r.get("vp", [])
        for c in CLUES:
            arr = [v.get(c) for v in vp if finite(v.get(c))]
            if not arr:
                continue
            out[c][lab].append((r["qid"], sum(arr) / len(arr)))
    return out


def average_ranks(vals):
    # vals: 有序值列表；返回每个位置的平均秩（1 基），并列同秩
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def auroc(bad, ok):
    # bad/ok: [(qid, val)]；返回 AUROC 与方向备注
    nb, no = len(bad), len(ok)
    if nb < 2 or no < 2:
        return None, None, None, None
    combined = [v for _, v in bad] + [v for _, v in ok]
    ranks = average_ranks(combined)
    rank_bad = ranks[:nb]
    u = sum(rank_bad) - nb * (nb + 1) / 2.0
    auc = u / (nb * no)
    mb = sum(v for _, v in bad) / nb
    mo = sum(v for _, v in ok) / no
    direction = "BAD>OK" if mb > mo else "BAD<OK"
    disc = auc if auc >= 0.5 else 1 - auc
    return auc, disc, direction, {"mean_B": mb, "mean_O": mo}


def best_threshold(bad, ok):
    # 扫两方向最优 balanced accuracy
    nb, no = len(bad), len(ok)
    if nb < 2 or no < 2:
        return None
    vals = sorted(set(v for _, v in bad + ok))
    cuts = []
    for i in range(len(vals) - 1):
        cuts.append((vals[i] + vals[i + 1]) / 2.0)
    cuts = [vals[0] - 1.0] + cuts + [vals[-1] + 1.0]
    best = {"ba": -1.0, "direction": None, "cut": None, "wrong": []}
    for direction in ("gt", "lt"):  # gt: >cut 判 BAD；lt: <cut 判 BAD
        for cut in cuts:
            tp = tn = 0
            wrong = []
            for q, v in bad:
                pred_bad = (v > cut) if direction == "gt" else (v < cut)
                if pred_bad:
                    tp += 1
                else:
                    wrong.append(q)
            for q, v in ok:
                pred_bad = (v > cut) if direction == "gt" else (v < cut)
                if not pred_bad:
                    tn += 1
                else:
                    wrong.append(q)
            ba = 0.5 * (tp / nb + tn / no)
            if ba > best["ba"]:
                best = {"ba": ba, "direction": direction, "cut": cut, "wrong": sorted(wrong)}
    return best


def clue_report(bundle):
    res = {}
    for c in CLUES:
        bad, ok = bundle[c]["BAD"], bundle[c]["OK"]
        auc, disc, direction, means = auroc(bad, ok)
        bt = best_threshold(bad, ok)
        res[c] = {
            "n_B": len(bad), "n_O": len(ok),
            "mean_B": means["mean_B"] if means else None,
            "mean_O": means["mean_O"] if means else None,
            "auroc": auc, "discrimination": disc, "direction": direction,
            "best_balanced_acc": bt["ba"] if bt else None,
            "best_direction": bt["direction"] if bt else None,
            "best_cut": bt["cut"] if bt else None,
            "wrong_qids": bt["wrong"] if bt else None,
        }
    return res


def cross_pair(led61, led62):
    m61 = {x["qid"]: x for x in led61}
    m62 = {x["qid"]: x for x in led62}
    qids = sorted(set(m61) & set(m62))
    pair = {"n_q": len(qids), "label_match": [], "label_diff": [],
            "count_match": [], "count_diff": []}
    for q in qids:
        a, b = m61[q], m62[q]
        if a["v4_label"] == b["v4_label"]:
            pair["label_match"].append(q)
        else:
            pair["label_diff"].append(q)
        if a["n_vp"] == b["n_vp"]:
            pair["count_match"].append(q)
        else:
            pair["count_diff"].append(q)
    return pair


def ledger(rows):
    return [{"qid": r["qid"], "v4_label": r.get("v4_label"),
             "n_vp": len(r.get("vp", []))} for r in rows]


def main():
    rows61 = load(F761)
    rows62 = load(F762)
    bundle61 = qlevel(rows61)
    bundle62 = qlevel(rows62)
    report = {
        "qlevel": {
            "p761": clue_report(bundle61),
            "p762": clue_report(bundle62),
        },
        "cross": cross_pair(ledger(rows61), ledger(rows62)),
    }
    out = os.path.join(REPORTS, "p903_qlevel_auroc.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for car in ("p761", "p762"):
        for c in CLUES:
            r = report["qlevel"][car][c]
            print(car, c, "nB", r["n_B"], "nO", r["n_O"],
                  "AUC", None if r["auroc"] is None else round(r["auroc"], 3),
                  "disc", None if r["discrimination"] is None else round(r["discrimination"], 3),
                  r["direction"], "ba", None if r["best_balanced_acc"] is None else round(r["best_balanced_acc"], 3),
                  r["best_direction"], "wrong", r["wrong_qids"])


if __name__ == "__main__":
    main()
