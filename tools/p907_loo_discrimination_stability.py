#!/usr/bin/env python3
# p907_loo_discrimination_stability.py
# 907 轮：三线索二分类判别力的留一（LOO）稳定性静态普查（纯代码侧，无 re 调用）。
# 背景：903/904 给的是全样本 AUROC，902 给的是全样本效应量；本轮补稳定性层——
#       题级逐题剔除后重算 AUROC，看弱判别力是否被个别极端题撑着；单点逐点剔除后
#       重算组均值差与 Cohen's d，看方向是否翻转。对应 PIT-1771（极端值撑假象）与
#       PIT-1791（组均值差≠单项区分）。
# 口径：
#   两层：qlevel（每题 vp 内有限值均值，每题一值）；pointlevel（混合单点，vp 内有限值）。
#   标签：v4_label，BAD 进错组、OK 进对组；UNJ/None/缺 不并入。
#   AUROC：U/(nB*nO)，并列平均秩；disc=max(AUROC,1-AUROC)；方向记 BAD 均值相对 OK 高/低。
#   Cohen's d：(mean_B-mean_O)/pooled_sd，pooled=sqrt(((nB-1)sB^2+(nO-1)sO^2)/(nB+nO-2))。
#   LOO：题级逐题从对应组剔除；单点逐点从对应组剔除；剔除后样本不足不出量记 None。
# 边界：同题多点不独立；题级 BAD 仅 4 道；n=20；历史数据不重跑；raw logits 未落盘；
#       本层只判稳定性，不做显著性推断、不扫阈值。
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


def qlevel(rows):
    """返回 {clue: {"BAD": [(qid, val)], "OK": [(qid, val)]}}。"""
    out = {c: {"BAD": [], "OK": []} for c in CLUES}
    for r in rows:
        y = label_bin(r.get("v4_label"))
        if y is None:
            continue
        grp = "BAD" if y == 1 else "OK"
        vp = r.get("vp", [])
        for c in CLUES:
            vals = [v[c] for v in vp if finite(v.get(c))]
            if vals:
                out[c][grp].append((r["qid"], statistics.mean(vals)))
    return out


def pointlevel(rows):
    """返回 {clue: {"BAD": [(qid, val)], "OK": [(qid, val)]}}。"""
    out = {c: {"BAD": [], "OK": []} for c in CLUES}
    for r in rows:
        y = label_bin(r.get("v4_label"))
        if y is None:
            continue
        grp = "BAD" if y == 1 else "OK"
        for c in CLUES:
            for v in r.get("vp", []):
                x = v.get(c)
                if finite(x):
                    out[c][grp].append((r["qid"], x))
    return out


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
        return None
    combined = [v for _, v in bad] + [v for _, v in ok]
    ranks = average_ranks(combined)
    rank_bad = ranks[:nb]
    u = sum(rank_bad) - nb * (nb + 1) / 2.0
    auc = u / (nb * no)
    mb = sum(v for _, v in bad) / nb
    mo = sum(v for _, v in ok) / no
    direction = "BAD>OK" if mb > mo else "BAD<OK"
    disc = auc if auc >= 0.5 else 1 - auc
    return {"auc": auc, "disc": disc, "direction": direction,
            "mean_B": mb, "mean_O": mo, "nB": nb, "nO": no}


def effect(bad, ok):
    nb, no = len(bad), len(ok)
    if nb < 2 or no < 2:
        return None
    mb = sum(v for _, v in bad) / nb
    mo = sum(v for _, v in ok) / no
    sb = statistics.stdev([v for _, v in bad])
    so = statistics.stdev([v for _, v in ok])
    pooled = math.sqrt(((nb - 1) * sb * sb + (no - 1) * so * so) / (nb + no - 2))
    d = (mb - mo) / pooled if pooled > 0 else None
    return {"mean_B": mb, "mean_O": mo, "mean_diff": mb - mo,
            "sd_B": sb, "sd_O": so, "d": d, "nB": nb, "nO": no}


def loo_qlevel(by):
    res = {}
    for c in CLUES:
        bad, ok = by[c]["BAD"], by[c]["OK"]
        full = auroc(bad, ok)
        if full is None:
            res[c] = {"full": None}
            continue
        loo = []
        # 剔除每一道 BAD 题
        for qid, val in bad:
            rest_bad = [b for b in bad if b[0] != qid]
            r = auroc(rest_bad, ok)
            if r is not None:
                loo.append({"removed_qid": qid, "removed_group": "BAD",
                            "loo_disc": r["disc"], "loo_direction": r["direction"],
                            "delta_disc": r["disc"] - full["disc"],
                            "dropped_random": r["disc"] <= 0.5})
        # 剔除每一道 OK 题
        for qid, val in ok:
            rest_ok = [o for o in ok if o[0] != qid]
            r = auroc(bad, rest_ok)
            if r is not None:
                loo.append({"removed_qid": qid, "removed_group": "OK",
                            "loo_disc": r["disc"], "loo_direction": r["direction"],
                            "delta_disc": r["disc"] - full["disc"],
                            "dropped_random": r["disc"] <= 0.5})
        discs = [x["loo_disc"] for x in loo]
        max_lever = max(loo, key=lambda x: abs(x["delta_disc"])) if loo else None
        res[c] = {"full": full,
                  "n_loo": len(loo),
                  "min_loo_disc": min(discs) if discs else None,
                  "max_loo_disc": max(discs) if discs else None,
                  "n_dropped_random": sum(1 for x in loo if x["dropped_random"]),
                  "max_leverage": max_lever,
                  "loo": loo}
    return res


def loo_pointlevel(by):
    res = {}
    for c in CLUES:
        bad, ok = by[c]["BAD"], by[c]["OK"]
        full = effect(bad, ok)
        if full is None or full["d"] is None:
            res[c] = {"full": None}
            continue
        full_sign = 1 if full["mean_diff"] > 0 else -1
        loo = []
        for idx, (qid, val) in enumerate(bad):
            rest_bad = [b for i, b in enumerate(bad) if i != idx]
            r = effect(rest_bad, ok)
            if r is not None and r["d"] is not None:
                flip = (1 if r["mean_diff"] > 0 else -1) != full_sign
                loo.append({"removed_qid": qid, "removed_group": "BAD",
                            "loo_mean_diff": r["mean_diff"], "loo_d": r["d"],
                            "delta_d": r["d"] - full["d"], "sign_flip": flip})
        for idx, (qid, val) in enumerate(ok):
            rest_ok = [o for i, o in enumerate(ok) if i != idx]
            r = effect(bad, rest_ok)
            if r is not None and r["d"] is not None:
                flip = (1 if r["mean_diff"] > 0 else -1) != full_sign
                loo.append({"removed_qid": qid, "removed_group": "OK",
                            "loo_mean_diff": r["mean_diff"], "loo_d": r["d"],
                            "delta_d": r["d"] - full["d"], "sign_flip": flip})
        ds = [x["loo_d"] for x in loo]
        max_lever = max(loo, key=lambda x: abs(x["delta_d"])) if loo else None
        res[c] = {"full": full,
                  "n_loo": len(loo),
                  "n_sign_flip": sum(1 for x in loo if x["sign_flip"]),
                  "min_loo_d": min(ds) if ds else None,
                  "max_loo_d": max(ds) if ds else None,
                  "max_leverage": max_lever,
                  "loo": loo}
    return res


def main():
    rows61, rows62 = load(F761), load(F762)
    report = {}
    for tag, rows in (("p761", rows61), ("p762", rows62)):
        report[tag] = {
            "qlevel": loo_qlevel(qlevel(rows)),
            "pointlevel": loo_pointlevel(pointlevel(rows)),
        }
    out = os.path.join(REPORTS, "p907_loo_discrimination_stability.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        for layer in ("qlevel", "pointlevel"):
            for c, r in report[tag][layer].items():
                if r.get("full") is None:
                    print(tag, layer, c, "insufficient")
                    continue
                fu = r["full"]
                if layer == "qlevel":
                    print(tag, layer, c, "full disc", round(fu["disc"], 3),
                          fu["direction"], "nB", fu["nB"], "nO", fu["nO"],
                          "min", None if r["min_loo_disc"] is None else round(r["min_loo_disc"], 3),
                          "max", None if r["max_loo_disc"] is None else round(r["max_loo_disc"], 3),
                          "drop", r["n_dropped_random"],
                          "lever", r["max_leverage"]["removed_qid"] if r["max_leverage"] else None)
                else:
                    print(tag, layer, c, "full d", round(fu["d"], 3),
                          "diff", round(fu["mean_diff"], 3), "nB", fu["nB"], "nO", fu["nO"],
                          "flip", r["n_sign_flip"],
                          "min", None if r["min_loo_d"] is None else round(r["min_loo_d"], 3),
                          "max", None if r["max_loo_d"] is None else round(r["max_loo_d"], 3),
                          "lever", r["max_leverage"]["removed_qid"] if r["max_leverage"] else None)


if __name__ == "__main__":
    main()
