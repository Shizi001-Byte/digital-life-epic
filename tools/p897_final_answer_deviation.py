#!/usr/bin/env python3
# p897 final-answer deviation (continuous) vs clue level census
# 末值偏差连续层对照：把 BAD/OK 二分类标签换成连续因变量，看线索水平是否随
# 末值偏差大小单调。
# 因变量（mf=model_final, gf=gold_final，均为数值才纳入）：
#   dist_abs = |mf-gf|
#   dist_rel = |mf-gf| / (|gf|+1e-6)  相对偏差
#   log_dist = log1p(dist_abs)
# 自变量（题级，vp 内均值）：ent / top1_p / dlp(digit_lp_mean) / n_vp
# 口径：
#   code BAD=1 / OK=0 / UNJ 跳过；mf 或 gf 为 None -> excluded unjudgeable
#   连续层 Spearman（并列平均秩，n<3 返回 None）；二分类秩相关作旁证
#   BAD 子集按 dist_rel 排序，列线索均值，BAD 内 Spearman n<5 记 None
#   跨载体按 qid 配对，rel Pearson/Spearman，分类 both_zero/both_nonzero/flip
# 纯代码侧统计，无正则、无 re。
import json, os, math, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
TOL = 1e-12


def load(f):
    p = os.path.join(REP, f)
    out = []
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def mean(xs):
    xs = list(xs)
    return statistics.mean(xs) if xs else None


def code(lab):
    if lab == "BAD":
        return 1
    if lab == "OK":
        return 0
    return None


def rank_values(vals):
    n = len(vals)
    order = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs, ys):
    xs = list(xs)
    ys = list(ys)
    n = len(xs)
    if n < 2:
        return None
    mx, my = mean(xs), mean(ys)
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0 or vy <= 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / (vx * vy) ** 0.5


def spearman(xs, ys):
    xs = list(xs)
    ys = list(ys)
    if len(xs) < 3:
        return None
    rx, ry = rank_values(xs), rank_values(ys)
    return pearson(rx, ry)


def finite(v):
    return v is not None and math.isfinite(v)


def clue_means(vp):
    vals = {c: [] for c in CLUES}
    for v in vp:
        if finite(v.get("ent")):
            vals["ent"].append(v["ent"])
        if finite(v.get("top1_p")):
            vals["top1_p"].append(v["top1_p"])
        if finite(v.get("digit_lp_mean")):
            vals["dlp"].append(v["digit_lp_mean"])
    return {c: mean(vals[c]) for c in CLUES}


def build_rows(recs):
    rows = []
    excluded = []
    for rec in recs:
        qid = rec["qid"]
        vp = rec.get("vp", [])
        mf = rec.get("model_final")
        gf = rec.get("gold_final")
        entry = {
            "qid": qid,
            "label": rec.get("label"),
            "v4_label": rec.get("v4_label"),
            "n_vp": len(vp),
            "code_label": code(rec.get("label")),
            "code_v4": code(rec.get("v4_label")),
            "mf": mf, "gf": gf,
        }
        if not finite(mf) or not finite(gf):
            excluded.append({"qid": qid, "reason": "unjudgeable",
                             "mf": mf, "gf": gf})
            rows.append(entry)
            continue
        entry["dist_abs"] = abs(mf - gf)
        entry["dist_rel"] = abs(mf - gf) / (abs(gf) + TOL)
        entry["log_dist"] = math.log1p(entry["dist_abs"])
        cm = clue_means(vp)
        entry.update(cm)
        rows.append(entry)
    return rows, excluded


def corr_block(rows, xkey, ykey):
    xs, ys, idx = [], [], []
    for r in rows:
        if finite(r.get(xkey)) and finite(r.get(ykey)) and r.get(xkey) is not None:
            xs.append(r[xkey])
            ys.append(r[ykey])
            idx.append(r["qid"])
    if len(xs) < 3:
        return {"n": len(xs), "spearman": None, "pearson": None}
    return {"n": len(xs), "spearman": spearman(xs, ys),
            "pearson": pearson(xs, ys)}


def main():
    result = {"carriers": {}, "cross": {}}
    by_carrier = {}
    for cname, fn in FILES.items():
        recs = load(fn)
        rows, excluded = build_rows(recs)
        by_carrier[cname] = rows
        included = [r for r in rows if finite(r.get("dist_rel"))]
        zero = [r["qid"] for r in included if r["dist_rel"] <= TOL]
        nonzero = [{"qid": r["qid"], "rel": round(r["dist_rel"], 4),
                    "abs": round(r["dist_abs"], 4)} for r in included if r["dist_rel"] > TOL]
        dist = {}
        for dk in ["dist_rel", "log_dist"]:
            dist[dk] = {}
            for ck in CLUES + ["n_vp"]:
                dist[dk][ck] = corr_block(included, ck, dk)
        binary = {}
        for ck in CLUES + ["n_vp"]:
            binary[ck] = corr_block(included, ck, "code_v4")
        bad = [r for r in included if r["code_v4"] == 1]
        bad_sorted = sorted(bad, key=lambda r: r["dist_rel"])
        bad_table = [{"qid": r["qid"], "rel": round(r["dist_rel"], 4),
                      "ent": r.get("ent"), "top1_p": r.get("top1_p"),
                      "dlp": r.get("dlp")} for r in bad_sorted]
        bad_inner = {}
        for ck in CLUES + ["n_vp"]:
            bad_inner[ck] = corr_block(bad, ck, "dist_rel")
        result["carriers"][cname] = {
            "n_total": len(rows),
            "n_included": len(included),
            "excluded": excluded,
            "zero_rel_qids": zero,
            "nonzero_rel": nonzero,
            "deviation_vs_clue": dist,
            "binary_vs_clue": binary,
            "bad_inner_table": bad_table,
            "bad_inner_corr": bad_inner,
        }

    # 跨载体配对：两载体 mf/gf 都有数值
    p761 = {r["qid"]: r for r in by_carrier["p761"]}
    p762 = {r["qid"]: r for r in by_carrier["p762"]}
    pair = []
    flip, both_zero, both_nonzero = [], [], []
    for q in sorted(set(p761) & set(p762)):
        a, b = p761[q], p762[q]
        if finite(a.get("dist_rel")) and finite(b.get("dist_rel")):
            pair.append({"qid": q, "rel_761": a["dist_rel"], "rel_762": b["dist_rel"]})
            az = a["dist_rel"] <= TOL
            bz = b["dist_rel"] <= TOL
            if az and bz:
                both_zero.append(q)
            elif not az and not bz:
                both_nonzero.append(q)
            else:
                flip.append(q)
    if pair:
        ra = [p["rel_761"] for p in pair]
        rb = [p["rel_762"] for p in pair]
        result["cross"] = {
            "n_pair": len(pair),
            "pearson": pearson(ra, rb),
            "spearman": spearman(ra, rb),
            "both_zero": both_zero,
            "both_nonzero": both_nonzero,
            "flip": flip,
            "pair": pair,
        }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "p897_final_answer_deviation.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("written", out)
    print("p761 included", result["carriers"]["p761"]["n_included"],
          "zero", len(zero), "nonzero", len(nonzero))
    print("cross pair", result["cross"]["n_pair"],
          "flip", flip, "pearson", result["cross"]["pearson"],
          "spearman", result["cross"]["spearman"])


if __name__ == "__main__":
    main()
