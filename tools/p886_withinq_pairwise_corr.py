# p886_withinq_pairwise_corr.py
# 题内配对相关 vs 题间(题级均值)相关 vs 全样本点级相关，三层解剖线索共线性来源。
# 纯代码侧统计，无 re 调用；非有限跳过；n<3 题内相关记 excluded。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"dlp": "digit_lp_mean"}
PAIRS = [("ent", "top1_p"), ("ent", "dlp"), ("top1_p", "dlp")]


def load(fn):
    rows = []
    for line in open(os.path.join(REPORTS, fn), encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def finite(v):
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def mean(xs):
    return sum(xs) / len(xs)


def rankdata(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / (sx * sy)


def spearman(xs, ys):
    if len(xs) < 3:
        return None
    rx, ry = rankdata(xs), rankdata(ys)
    return pearson(rx, ry)


def clue(vp, c):
    f = FIELD.get(c, c)
    return vp.get(f)


def label_code(row, own):
    lab = row["label"] if own == "p761" else row["v4_label"]
    if lab == "BAD":
        return 1
    if lab == "OK":
        return 0
    return None  # UNJ 跳过


def summarize(vals):
    vals = [v for v in vals if finite(v)]
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    return {
        "n": len(s),
        "median": statistics.median(s),
        "mean": mean(s),
        "q1": s[len(s) // 4],
        "q3": s[len(s) * 3 // 4],
        "neg_share": sum(1 for v in s if v < 0) / len(s),
    }


result = {}
for carrier, fn in FILES.items():
    rows = load(fn)
    by_q = {}
    fmean = {}
    own = carrier
    for r in rows:
        vps = r["vp"]
        by_q[r["qid"]] = vps
        fmean[r["qid"]] = {c: mean([clue(v, c) for v in vps if finite(clue(v, c))])
                           if any(finite(clue(v, c)) for v in vps) else None
                           for c in CLUES}

    # 全样本点级相关（pooled vp 点混起来）
    pooled = {c: [clue(v, c) for vps in by_q.values() for v in vps if finite(clue(v, c))]
              for c in CLUES}
    # 题间：题级均值
    bq = {c: [fmean[q][c] for q in fmean if finite(fmean[q][c])] for c in CLUES}

    layer = {"pooled": {}, "between": {}, "within": {}, "excluded": [], "by_q": {}}
    for a, b in PAIRS:
        layer["pooled"][f"{a}__{b}"] = {
            "pearson": pearson(pooled[a], pooled[b]),
            "spearman": spearman(pooled[a], pooled[b]),
        }
        layer["between"][f"{a}__{b}"] = {
            "pearson": pearson(bq[a], bq[b]),
            "spearman": spearman(bq[a], bq[b]),
        }

        # 题内逐题相关
        within_pearson, within_spearman = [], []
        per_q = {}
        for qid, vps in sorted(by_q.items()):
            xa, xb = [clue(v, a) for v in vps], [clue(v, b) for v in vps]
            keep = [finite(x) and finite(y) for x, y in zip(xa, xb)]
            xa = [x for x, k in zip(xa, keep) if k]
            xb = [y for y, k in zip(xb, keep) if k]
            if len(xa) < 3:
                layer["excluded"].append(qid)
                continue
            p = pearson(xa, xb)
            s = spearman(xa, xb)
            per_q[qid] = {"n": len(xa), "pearson": p, "spearman": s}
            if finite(p):
                within_pearson.append(p)
            if finite(s):
                within_spearman.append(s)
        layer["within"][f"{a}__{b}"] = {
            "pearson": summarize(within_pearson),
            "spearman": summarize(within_spearman),
        }
        layer["by_q"][f"{a}__{b}"] = per_q

    # 题内 |spearman| vs 标签（按题分组中位），用 ent__top1_p 一对
    tag = {"BAD": [], "OK": []}
    for qid, vps in by_q.items():
        row = next(r for r in rows if r["qid"] == qid)
        lc = label_code(row, own)
        if lc is None:
            continue
        ent = [clue(v, "ent") for v in vps]
        tp = [clue(v, "top1_p") for v in vps]
        keep = [finite(x) and finite(y) for x, y in zip(ent, tp)]
        ent = [x for x, k in zip(ent, keep) if k]
        tp = [y for y, k in zip(tp, keep) if k]
        if len(ent) < 3:
            continue
        sp = spearman(ent, tp)
        if finite(sp):
            tag["BAD" if lc == 1 else "OK"].append(abs(sp))
    layer["within_absrho_by_label"] = {
        "BAD": summarize(tag["BAD"]),
        "OK": summarize(tag["OK"]),
    }
    result[carrier] = layer

# 跨载体符号一致（题内 ent__top1_p spearman）
agree, disagree, total = 0, 0, 0
detail = {}
for qid in range(20):
    a = result["p761"]["by_q"]["ent__top1_p"].get(qid)
    b = result["p762"]["by_q"]["ent__top1_p"].get(qid)
    if a and b and finite(a["spearman"]) and finite(b["spearman"]):
        sa, sb = math.copysign(1, a["spearman"]), math.copysign(1, b["spearman"])
        total += 1
        if sa == sb:
            agree += 1
        else:
            disagree += 1
        detail[qid] = {"p761": a["spearman"], "p762": b["spearman"], "same_sign": sa == sb}
result["cross_carrier"] = {"n": total, "agree": agree, "disagree": disagree, "detail": detail}

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p886_withinq_pairwise_corr.json")
json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", out)
for car in result:
    if car == "cross_carrier":
        continue
    L = result[car]
    print("\n==", car, "==")
    for pr in [f"{a}__{b}" for a, b in PAIRS]:
        po = L["pooled"][pr]
        be = L["between"][pr]
        wi = L["within"][pr]["spearman"]
        print(f" {pr}: pooled rho={po['spearman']:.3f} between rho={be['spearman']} "
              f"within rho median={wi.get('median')} neg={wi.get('neg_share')} n={wi.get('n')}")
print("\ncross sign agree:", result["cross_carrier"]["agree"], "/", result["cross_carrier"]["n"],
      "disagree", result["cross_carrier"]["disagree"])
