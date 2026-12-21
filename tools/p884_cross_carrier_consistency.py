# p884: 跨载体题级线索水平一致性静态普查
# 同一题在 p761(v3 新采样) 与 p762(v4 旧链重放) 两次采样上，题内线索均值是否同向。
# 纯代码侧统计，无正则；不加载模型，不花 API。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p884/p884_cross_carrier_consistency.json"

CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}


def load(fn):
    rows = {}
    for line in open(os.path.join(REPORTS, fn), encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        rows[r["qid"]] = r
    return rows


def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def fmean(vp, clue):
    vals = [p[FIELD[clue]] for p in vp if finite(p[FIELD[clue]])]
    return statistics.mean(vals) if vals else None


def rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def pearson(x, y):
    n = len(x)
    if n < 3:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx <= 0 or vy <= 0:
        return None
    cov = sum((a - mx) * (b - my) for a, b in zip(x, y))
    return cov / math.sqrt(vx * vy)


def spearman(x, y):
    if len(x) < 3:
        return None
    return pearson(rank(x), rank(y))


def label_code(lab):
    return 1 if lab == "BAD" else 0 if lab == "OK" else None


def main():
    a = load("p761_value_points.jsonl")
    b = load("p762_value_points.jsonl")

    # 配对：两载体都有 vp 且线索可算
    paired = []
    excluded = []
    for q in sorted(set(a) & set(b)):
        va, vb = a[q]["vp"], b[q]["vp"]
        if len(va) == 0 or len(vb) == 0:
            excluded.append({"qid": q, "reason": "zero_vp", "n761": len(va), "n762": len(vb)})
            continue
        rec = {"qid": q, "n761": len(va), "n762": len(vb),
               "label761": a[q]["label"], "label762": b[q]["label"],
               "v4_761": a[q]["v4_label"], "v4_762": b[q]["v4_label"]}
        ok = True
        for c in CLUES:
            fa, fb = fmean(va, c), fmean(vb, c)
            if fa is None or fb is None:
                ok = False
            rec["m761_" + c] = fa
            rec["m762_" + c] = fb
        if not ok:
            excluded.append({"qid": q, "reason": "non_finite", "n761": len(va), "n762": len(vb)})
            continue
        paired.append(rec)

    n = len(paired)

    # 标签一致性
    label_flip = []
    for r in paired:
        if r["label761"] != r["label762"]:
            label_flip.append({"qid": r["qid"], "l761": r["label761"], "l762": r["label762"]})
    v4_flip = []
    for r in paired:
        if r["v4_761"] != r["v4_762"]:
            v4_flip.append({"qid": r["qid"], "v4_761": r["v4_761"], "v4_762": r["v4_762"]})

    # 跨载体水平相关
    cross = {}
    for c in CLUES:
        x = [r["m761_" + c] for r in paired]
        y = [r["m762_" + c] for r in paired]
        cross[c] = {
            "pearson": pearson(x, y),
            "spearman": spearman(x, y),
            "mean761": statistics.mean(x),
            "mean762": statistics.mean(y),
            "mean_diff_762_minus_761": statistics.mean(y) - statistics.mean(x),
        }

    # 两载体水平差 vs 对错标签（分别按 761/762 own 标签编码）
    def diff_vs_label(which_label):
        out = {}
        for c in CLUES:
            d = []
            lab = []
            for r in paired:
                code = label_code(r[which_label])
                if code is None:
                    continue
                d.append(r["m762_" + c] - r["m761_" + c])
                lab.append(code)
            out[c] = {"diff_spearman_vs_label": spearman(d, lab), "n": len(d)}
        return out

    diff_vs_lab761 = diff_vs_label("label761")
    diff_vs_lab762 = diff_vs_label("label762")

    # 题内 n_vp 对齐
    nvp_diff = [{"qid": r["qid"], "n761": r["n761"], "n762": r["n762"]} for r in paired]

    # 同源/分叉子集分层：三线索均值差绝对值都 <1e-6 记 same，否则 divergent
    same, divergent = [], []
    for r in paired:
        d_ent = abs(r["m762_ent"] - r["m761_ent"])
        d_tp = abs(r["m762_top1_p"] - r["m761_top1_p"])
        d_dlp = abs(r["m762_dlp"] - r["m761_dlp"])
        bucket = {"qid": r["qid"], "d_ent": d_ent, "d_tp": d_tp, "d_dlp": d_dlp}
        if d_ent < 1e-6 and d_tp < 1e-6 and d_dlp < 1e-6:
            same.append(bucket)
        else:
            divergent.append(bucket)

    result = {
        "n_paired": n,
        "excluded": excluded,
        "label_flip_own": label_flip,
        "label_flip_v4": v4_flip,
        "cross_carrier_correlation": cross,
        "diff_vs_label761": diff_vs_lab761,
        "diff_vs_label762": diff_vs_lab762,
        "nvp_alignment": nvp_diff,
        "same_value_questions": [x["qid"] for x in same],
        "divergent_questions": [x["qid"] for x in divergent],
        "same_n": len(same),
        "divergent_n": len(divergent),
        "paired": [{"qid": r["qid"], "n761": r["n761"], "n762": r["n762"],
                    "label761": r["label761"], "label762": r["label762"],
                    "m761_ent": r["m761_ent"], "m762_ent": r["m762_ent"],
                    "m761_tp": r["m761_top1_p"], "m762_tp": r["m762_top1_p"],
                    "m761_dlp": r["m761_dlp"], "m762_dlp": r["m762_dlp"]} for r in paired],
    }

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("n_paired:", n, "excluded:", excluded)
    print("label_flip_own:", label_flip)
    print("label_flip_v4:", v4_flip)
    for c in CLUES:
        cc = cross[c]
        print(c, "pearson=%.4f spearman=%.4f mean761=%.4f mean762=%.4f diff=%.4f" % (
            cc["pearson"], cc["spearman"], cc["mean761"], cc["mean762"], cc["mean_diff_762_minus_761"]))
    print("diff_vs_label761:", {c: round(v["diff_spearman_vs_label"], 4) if v["diff_spearman_vs_label"] is not None else None for c, v in diff_vs_lab761.items()})
    print("diff_vs_label762:", {c: round(v["diff_spearman_vs_label"], 4) if v["diff_spearman_vs_label"] is not None else None for c, v in diff_vs_lab762.items()})
    print("same_n:", len(same), "same_q:", [x["qid"] for x in same])
    print("divergent_n:", len(divergent), "div_q:", [x["qid"] for x in divergent])


if __name__ == "__main__":
    main()
