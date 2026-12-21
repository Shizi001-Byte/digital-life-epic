#!/usr/bin/env python3
# p894 vp location span vs final-answer label census
# 落值点集合在链上的位置跨度（line 行距跨度、tok BPE 位置跨度）对照末值对错；
# 附 top1_is_digit 占比 digit_ratio、p514 整链 token 长度 n_tok。
# 口径：BAD=1 / OK=0 / UNJ 跳过；p761 用 label，p762 用 v4_label。
# 边界注记：line 是原文行号（1-indexed），不是步序号，跨度受换行切分影响；
#           单点 vp 跨度记 0；零 vp 题单列 excluded。纯代码侧统计，无正则、无 re。
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
FEATURES = ["line_span", "tok_span", "digit_ratio"]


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


def build_rows(recs, tok_map):
    rows = []
    excluded = []
    for rec in recs:
        qid = rec["qid"]
        vp = rec["vp"]
        n_vp = len(vp)
        if n_vp == 0:
            excluded.append({"qid": qid, "reason": "n_vp=0"})
            entry = {
                "qid": qid,
                "label": rec.get("label"),
                "v4_label": rec.get("v4_label"),
                "n_vp": 0,
                "line_span": None,
                "tok_span": None,
                "digit_ratio": None,
                "n_tok": tok_map[qid]["n_tok"] if qid in tok_map else None,
                "code_label": code(rec.get("label")),
                "code_v4": code(rec.get("v4_label")),
            }
            rows.append(entry)
            continue
        lines = [v["line"] for v in vp]
        toks = [v["tok"] for v in vp]
        digit = sum(1 for v in vp if v["top1_is_digit"])
        entry = {
            "qid": qid,
            "label": rec.get("label"),
            "v4_label": rec.get("v4_label"),
            "n_vp": n_vp,
            "line_min": min(lines),
            "line_max": max(lines),
            "line_span": max(lines) - min(lines),
            "tok_min": min(toks),
            "tok_max": max(toks),
            "tok_span": max(toks) - min(toks),
            "digit_n": digit,
            "digit_ratio": digit / n_vp,
            "n_tok": tok_map[qid]["n_tok"] if qid in tok_map else None,
            "code_label": code(rec.get("label")),
            "code_v4": code(rec.get("v4_label")),
        }
        if n_vp == 1:
            entry["note"] = "single_vp_span_zero"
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
    feats = FEATURES + ["n_tok"]
    for f in feats:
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
    tok_map = {x["qid"]: x for x in p514}
    result = {"carriers": {}, "cross": {}}
    for tag, f in FILES.items():
        recs = load(f)
        rows, excluded = build_rows(recs, tok_map)
        own = "code_label" if tag == "p761" else "code_v4"
        result["carriers"][tag] = {
            "own_label": "label" if tag == "p761" else "v4_label",
            "summary": summarize(rows, own),
            "excluded": excluded,
            "rows": rows,
        }
    r61 = {r["qid"]: r for r in result["carriers"]["p761"]["rows"]}
    r62 = {r["qid"]: r for r in result["carriers"]["p762"]["rows"]}
    paired = sorted(set(r61) & set(r62))
    cross = {"n_paired": len(paired)}
    for f in ("line_span", "tok_span"):
        x1 = [r61[q][f] for q in paired if r61[q][f] is not None]
        x2 = [r62[q][f] for q in paired if r61[q][f] is not None]
        qids = [q for q in paired if r61[q][f] is not None]
        cross[f + "_pearson"] = pearson(x1, x2)
        cross[f + "_spearman"] = spearman(x1, x2)
        cross[f + "_diff_qids"] = [q for q in qids if r61[q][f] != r62[q][f]]
    result["cross"] = cross
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p894_vp_span.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "n_q", s["n_q"])
        for f in FEATURES + ["n_tok"]:
            print(" ", f, "BAD", s["feature"][f]["BAD"], "OK", s["feature"][f]["OK"],
                  "rank", s["rank_vs_label"][f])
    print("cross", cross)


if __name__ == "__main__":
    main()
