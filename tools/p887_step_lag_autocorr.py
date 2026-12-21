# p887_step_lag_autocorr.py
# 步骤级 lag-1 自相关与相邻差分静态普查：相邻步线索是否平滑弥散，还是有步骤间跳变。
# 对应判决③机制「注意力弥散导致 logits 无步骤级特异性」。纯静态现象分层，不升格机制结论。
# 纯代码侧统计，无 re 调用；非有限跳过；n<4 题内 lag-1 记 excluded。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"dlp": "digit_lp_mean"}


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
    xs = list(xs)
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
    return vp.get(FIELD.get(c, c))


def label_code(row, own):
    lab = row["label"] if own == "p761" else row["v4_label"]
    if lab == "BAD":
        return 1
    if lab == "OK":
        return 0
    return None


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


def per_question(vps):
    # 按 (line, tok) 升序；逐线索取有限序列
    order = sorted(vps, key=lambda v: (v.get("line") or 0, v.get("tok") or 0))
    seq = {}
    for c in CLUES:
        xs = [clue(v, c) for v in order]
        keep = [finite(x) for x in xs]
        xs = [x for x, k in zip(xs, keep) if k]
        seq[c] = xs
    return seq


result = {}
for carrier, fn in FILES.items():
    rows = load(fn)
    own = carrier
    layer = {"excluded": [], "by_q": {}, "by_clue": {}, "by_label": {}, "qlevel_spearman": {}}
    per_q_record = {}

    for r in rows:
        qid = r["qid"]
        seq = per_question(r["vp"])
        rec = {"n": {c: len(seq[c]) for c in CLUES}}
        excluded_q = False
        for c in CLUES:
            xs = seq[c]
            n = len(xs)
            if n < 4:
                excluded_q = True
                rec[c] = {"n": n, "lag1": None, "diff_mean_abs": None,
                          "diff_std": None, "sign_persist": None, "end_minus_start": None}
                continue
            lag1 = pearson(xs[1:], xs[:-1])
            diff = [xs[t] - xs[t - 1] for t in range(1, n)]
            diff_ma = mean(abs(d) for d in diff)
            diff_std = statistics.stdev(diff) if len(diff) >= 2 else None
            if len(diff) >= 2:
                persist = mean(1.0 if diff[t] * diff[t - 1] > 0 else 0.0
                               for t in range(1, len(diff)))
            else:
                persist = None
            rec[c] = {
                "n": n,
                "lag1": lag1,
                "diff_mean_abs": diff_ma,
                "diff_std": diff_std,
                "sign_persist": persist,
                "end_minus_start": xs[-1] - xs[0],
            }
        if excluded_q and all(rec[c]["n"] < 4 for c in CLUES):
            layer["excluded"].append(qid)
        per_q_record[qid] = rec

    layer["by_q"] = per_q_record

    # 题级汇总（按线索）
    for c in CLUES:
        lag, dma, dstd, persist = [], [], [], []
        for qid, rec in per_q_record.items():
            if finite(rec[c]["lag1"]):
                lag.append(rec[c]["lag1"])
            if finite(rec[c]["diff_mean_abs"]):
                dma.append(rec[c]["diff_mean_abs"])
            if finite(rec[c]["diff_std"]):
                dstd.append(rec[c]["diff_std"])
            if finite(rec[c]["sign_persist"]):
                persist.append(rec[c]["sign_persist"])
        layer["by_clue"][c] = {
            "lag1": summarize(lag),
            "diff_mean_abs": summarize(dma),
            "diff_std": summarize(dstd),
            "sign_persist": summarize(persist),
        }

    # 按标签分组（题级 lag1 与 diff_mean_abs）
    tag = {"BAD": {"lag1": {}, "dma": {}}, "OK": {"lag1": {}, "dma": {}}}
    for c in CLUES:
        tag["BAD"]["lag1"][c] = []
        tag["OK"]["lag1"][c] = []
        tag["BAD"]["dma"][c] = []
        tag["OK"]["dma"][c] = []
    label_pts = {c: {"x": [], "y": []} for c in CLUES}  # 题级线索值 vs 标签

    for r in rows:
        qid = r["qid"]
        lc = label_code(r, own)
        if lc is None:
            continue
        rec = per_q_record[qid]
        for c in CLUES:
            if finite(rec[c]["lag1"]):
                grp = "BAD" if lc == 1 else "OK"
                tag[grp]["lag1"][c].append(rec[c]["lag1"])
                tag[grp]["dma"][c].append(rec[c]["diff_mean_abs"])
                label_pts[c]["x"].append(rec[c]["lag1"])
                label_pts[c]["y"].append(lc)

    layer["by_label"] = {
        grp: {c: {"lag1": summarize(tag[grp]["lag1"][c]),
                  "diff_mean_abs": summarize(tag[grp]["dma"][c])}
              for c in CLUES}
        for grp in ["BAD", "OK"]
    }
    for c in CLUES:
        layer["qlevel_spearman"][c] = spearman(label_pts[c]["x"], label_pts[c]["y"])

    result[carrier] = layer

# 跨载体 lag1 符号一致（ent）
agree, disagree, total = 0, 0, 0
detail = {}
for qid in range(20):
    a = result["p761"]["by_q"].get(qid, {}).get("ent")
    b = result["p762"]["by_q"].get(qid, {}).get("ent")
    if a and b and finite(a["lag1"]) and finite(b["lag1"]):
        sa, sb = math.copysign(1, a["lag1"]), math.copysign(1, b["lag1"])
        total += 1
        if sa == sb:
            agree += 1
        else:
            disagree += 1
        detail[qid] = {"p761": a["lag1"], "p762": b["lag1"], "same_sign": sa == sb}
result["cross_carrier"] = {"n": total, "agree": agree, "disagree": disagree, "detail": detail}

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p887_step_lag_autocorr.json")
json.dump(result, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("written", out)
for car in result:
    if car == "cross_carrier":
        continue
    L = result[car]
    print("\n==", car, "== excluded:", L["excluded"])
    for c in CLUES:
        bc = L["by_clue"][c]
        print(f" {c}: lag1 median={bc['lag1'].get('median')} neg={bc['lag1'].get('neg_share')} "
              f"n={bc['lag1'].get('n')} | diff_ma median={bc['diff_mean_abs'].get('median')} "
              f"persist median={bc['sign_persist'].get('median')}")
    print(" qlevel spearman lag1 vs label:", {c: L["qlevel_spearman"][c] for c in CLUES})
print("\ncross lag1 sign agree:", result["cross_carrier"]["agree"], "/", result["cross_carrier"]["n"],
      "disagree", result["cross_carrier"]["disagree"])
