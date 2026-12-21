#!/usr/bin/env python3
# p893 vp density and chain segment count vs final-answer label census
# 落值点密度（n_vp，等式围栏收进的 vp 个数）与链段数（n_steps，p514 句/换行切分段数）
# 对照末值对错标签；参考比值 ratio=n_vp/n_steps（n_steps>0 才取，否则 None）。
# 口径：BAD=1 / OK=0 / UNJ 跳过；p761 用 label，p762 用 v4_label。
# 混杂注记：n_steps 与 n_vp 弱相关，ratio 受 n_steps=0 / n_steps=46 异常值污染，
#           只作参考量，不解读为围栏覆盖率。纯代码侧统计，无正则、无 re。
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
FEATURES = ["n_vp", "n_steps", "ratio"]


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


def med(xs):
    xs = list(xs)
    return statistics.median(xs) if xs else None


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
        avg = (i + j) / 2.0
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


def build_rows(recs, steps_map):
    rows = []
    excluded = []
    for rec in recs:
        qid = rec["qid"]
        vp = rec["vp"]
        n_vp = len(vp)
        n_vp_disk = rec.get("n_vp")
        n_steps = steps_map[qid]["n_steps"] if qid in steps_map else None
        ratio = n_vp / n_steps if (n_steps is not None and n_steps > 0) else None
        lab = code(rec.get("label"))
        v4 = code(rec.get("v4_label"))
        entry = {
            "qid": qid,
            "label": rec.get("label"),
            "v4_label": rec.get("v4_label"),
            "n_vp": n_vp,
            "n_vp_disk": n_vp_disk,
            "n_vp_match_disk": n_vp == n_vp_disk,
            "n_steps": n_steps,
            "ratio": ratio,
            "code_label": lab,
            "code_v4": v4,
        }
        if n_vp == 0:
            excluded.append({"qid": qid, "reason": "n_vp=0"})
        rows.append(entry)
    return rows, excluded


def summarize(rows, own_key):
    by = {"BAD": [], "OK": []}
    for r in rows:
        c = r[own_key]
        if c == 1:
            by["BAD"].append(r)
        elif c == 0:
            by["OK"].append(r)
    out = {"n_q": len(rows), "feature": {}, "rank_vs_label": {}}
    for f in FEATURES:
        col = {}
        for grp in ("BAD", "OK"):
            g = by[grp]
            vals = [r[f] for r in g if r[f] is not None]
            col[grp] = {"n": len(g), "mean": mean(vals), "median": med(vals)}
        d_rows = [(r, r[own_key]) for r in rows if r[f] is not None and r[own_key] is not None]
        if len(d_rows) >= 3:
            out["rank_vs_label"][f] = spearman([r[f] for r, _ in d_rows], [c for _, c in d_rows])
        else:
            out["rank_vs_label"][f] = None
        all_vals = [r[f] for r in rows if r[f] is not None]
        col["all"] = {"n": len(all_vals), "mean": mean(all_vals), "median": med(all_vals)}
        out["feature"][f] = col
    return out


def main():
    p514 = load("p514_chains.jsonl")
    steps_map = {x["qid"]: x for x in p514}
    result = {"carriers": {}, "cross": {}, "confound": {}}
    for tag, f in FILES.items():
        recs = load(f)
        rows, excluded = build_rows(recs, steps_map)
        own = "code_label" if tag == "p761" else "code_v4"
        result["carriers"][tag] = {
            "own_label": "label" if tag == "p761" else "v4_label",
            "summary": summarize(rows, own),
            "excluded": excluded,
            "rows": rows,
        }
        result["confound"]["n_steps_nvp_pearson_" + tag] = pearson(
            [r["n_steps"] for r in rows if r["n_steps"] is not None],
            [r["n_vp"] for r in rows if r["n_steps"] is not None],
        )
    r61 = {r["qid"]: r for r in result["carriers"]["p761"]["rows"]}
    r62 = {r["qid"]: r for r in result["carriers"]["p762"]["rows"]}
    paired = sorted(set(r61) & set(r62))
    x1 = [r61[q]["n_vp"] for q in paired]
    x2 = [r62[q]["n_vp"] for q in paired]
    result["cross"] = {
        "n_paired": len(paired),
        "n_vp_pearson": pearson(x1, x2),
        "n_vp_spearman": spearman(x1, x2),
        "abs_diff": {q: abs(r61[q]["n_vp"] - r62[q]["n_vp"]) for q in paired},
        "diff_qids": [q for q in paired if r61[q]["n_vp"] != r62[q]["n_vp"]],
    }
    result["confound"]["anomaly_qids"] = {
        "n_steps_eq_0": [q for q in paired if r61[q]["n_steps"] == 0],
        "n_steps_ge_10": [q for q in paired if r61[q]["n_steps"] is not None and r61[q]["n_steps"] >= 10],
    }
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p893_vp_density.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "n_q", s["n_q"])
        for f in FEATURES:
            print(" ", f, "BAD", s["feature"][f]["BAD"], "OK", s["feature"][f]["OK"],
                  "rank", s["rank_vs_label"][f])
    print("cross", result["cross"]["n_paired"], "pearson", result["cross"]["n_vp_pearson"],
          "spearman", result["cross"]["n_vp_spearman"], "diff", result["cross"]["diff_qids"])
    print("confound", result["confound"])


if __name__ == "__main__":
    main()
