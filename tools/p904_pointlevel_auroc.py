#!/usr/bin/env python3
# p904_pointlevel_auroc.py
# 904 轮：步骤级（单点）线索二分类判别力 AUROC 普查（纯代码侧，无 re 调用）。
# 背景：判决③两个失败机制之一是“注意力弥散导致 logits 无步骤级特异性”。903 已在题级
#       均值层算过 AUROC；本轮把所有落值点平铺到单点层，复算外部 logits 三线索
#       （ent/top1_p/digit_lp_mean）在 BAD/OK 步骤上的排序判别力，直接对照“步骤级
#       有无特异性”这一命题，并与 903 题级均值 AUROC 并列看信号落在哪一层。
# 口径：
#   标签 v4_label：BAD=1 / OK=0；UNJ/None 不进对照。
#   单点 bundle[c]["BAD"]/["OK"] = [(qid, val)]，val 取 vp 内该线索有限值。
#   AUROC = U/(nB*nO)，U = BAD 秩和 - nB(nB+1)/2；并列取平均秩；原始方向不翻转，
#           disc = max(AUROC, 1-AUROC)；方向记 BAD 均值相对 OK 高/低；另报组中位数。
#   题内 z 标准化是单调变换，不改变秩，单点层 AUROC 与混合层相同，不重复算层 B。
# 边界：同题多点不独立（题内相关），AUROC 只作点级排序量级，不做显著性推断、不外推；
#       不扫最优阈值（单点层阈值 ba 同样是样本内过拟合上界，903 已证，不重复造）；
#       n=20、纳入 BAD 题少；历史数据不重跑。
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


def average_ranks(vals):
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
    nb, no = len(bad), len(ok)
    if nb < 2 or no < 2:
        return None, None, None, None
    combined = [v for _, v in bad] + [v for _, v in ok]
    ranks = average_ranks(combined)
    rank_bad = ranks[:nb]
    u = sum(rank_bad) - nb * (nb + 1) / 2.0
    auc = u / (nb * no)
    mb = statistics.mean(v for _, v in bad)
    mo = statistics.mean(v for _, v in ok)
    med_b = statistics.median(v for _, v in bad)
    med_o = statistics.median(v for _, v in ok)
    direction = "BAD>OK" if mb > mo else "BAD<OK"
    disc = auc if auc >= 0.5 else 1 - auc
    return auc, disc, direction, {"mean_B": mb, "mean_O": mo,
                                  "med_B": med_b, "med_O": med_o}


def pointlevel(rows):
    out = {c: {"BAD": [], "OK": []} for c in CLUES}
    for r in rows:
        lab = r.get("v4_label")
        if lab not in ("BAD", "OK"):
            continue
        vp = r.get("vp", [])
        for c in CLUES:
            for v in vp:
                x = v.get(c)
                if finite(x):
                    out[c][lab].append((r["qid"], x))
    return out


def clue_report(bundle):
    res = {}
    for c in CLUES:
        bad, ok = bundle[c]["BAD"], bundle[c]["OK"]
        auc, disc, direction, stat = auroc(bad, ok)
        res[c] = {
            "n_B": len(bad), "n_O": len(ok),
            "mean_B": stat["mean_B"] if stat else None,
            "mean_O": stat["mean_O"] if stat else None,
            "med_B": stat["med_B"] if stat else None,
            "med_O": stat["med_O"] if stat else None,
            "auroc": auc, "discrimination": disc, "direction": direction,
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
    bundle61 = pointlevel(rows61)
    bundle62 = pointlevel(rows62)
    report = {
        "pointlevel": {
            "p761": clue_report(bundle61),
            "p762": clue_report(bundle62),
        },
        "cross": cross_pair(ledger(rows61), ledger(rows62)),
    }
    out = os.path.join(REPORTS, "p904_pointlevel_auroc.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for car in ("p761", "p762"):
        for c in CLUES:
            r = report["pointlevel"][car][c]
            print(car, c, "nB", r["n_B"], "nO", r["n_O"],
                  "AUC", None if r["auroc"] is None else round(r["auroc"], 3),
                  "disc", None if r["discrimination"] is None else round(r["discrimination"], 3),
                  r["direction"],
                  "medB", None if r["med_B"] is None else round(r["med_B"], 3),
                  "medO", None if r["med_O"] is None else round(r["med_O"], 3))


if __name__ == "__main__":
    main()
