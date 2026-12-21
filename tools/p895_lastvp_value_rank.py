#!/usr/bin/env python3
# p895 last-vp value rank and form vs final-answer label census
# 末等式右值（链上按 line 排序后的最后一个落值点）数值位次与形态对照末值对错静态普查。
# 数值特征：v_mean/v_median/v_max/v_min/v_span/last_value/int_ratio；
# 位次：last_is_max（末等式右值是否为链内最大右值）、last_rank（降序并列平均秩，1=最大）；
# 命中候选：last_is_mf（末右值==model_final）、last_is_gf（末右值==gold_final，仅标同值候选，
#           角色判定留人工，见 PIT-1848；不据此下链内末值对错结论）。
# 口径：BAD=1 / OK=0 / UNJ 跳过；p761 用 label，p762 用 v4_label；零 vp 题单列 excluded。
# 纯代码侧统计，无正则、无 re。
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
NUM_FEATS = ["v_mean", "v_median", "v_max", "v_min", "v_span", "last_value", "last_rank", "int_ratio"]
BOOL_FEATS = ["last_is_max", "last_is_mf", "last_is_gf"]
TOL = 1e-6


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
    # 升序并列平均秩，1 为最小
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


def close(a, b):
    if a is None or b is None:
        return None
    return abs(a - b) <= TOL


def build_rows(recs):
    rows = []
    excluded = []
    for rec in recs:
        qid = rec["qid"]
        vp = rec["vp"]
        n_vp = len(vp)
        mf = rec.get("model_final")
        gf = rec.get("gold_final")
        if n_vp == 0:
            excluded.append({"qid": qid, "reason": "n_vp=0"})
            rows.append({
                "qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"),
                "n_vp": 0, "code_label": code(rec.get("label")), "code_v4": code(rec.get("v4_label")),
            })
            continue
        ordered = sorted(vp, key=lambda v: v["line"])
        vals = [v["value"] for v in ordered if v["value"] is not None]
        if not vals:
            excluded.append({"qid": qid, "reason": "no_numeric_value"})
            rows.append({
                "qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"),
                "n_vp": n_vp, "code_label": code(rec.get("label")), "code_v4": code(rec.get("v4_label")),
            })
            continue
        last = ordered[-1]
        last_value = last["value"]
        vmax = max(vals)
        vmin = min(vals)
        # 降序并列平均秩：升序秩反转为 n+1-升序秩
        asc = rank_values(vals)
        last_pos = len(vals) - 1
        last_rank = len(vals) + 1.0 - asc[last_pos]
        int_n = sum(1 for v in vals if v == round(v))
        entry = {
            "qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"),
            "n_vp": n_vp,
            "v_mean": mean(vals), "v_median": med(vals), "v_max": vmax, "v_min": vmin,
            "v_span": vmax - vmin, "last_value": last_value,
            "int_ratio": int_n / len(vals),
            "last_is_max": close(last_value, vmax) == True,
            "last_rank": last_rank,
            "last_is_mf": close(last_value, mf),
            "last_is_gf": close(last_value, gf),
            "code_label": code(rec.get("label")), "code_v4": code(rec.get("v4_label")),
        }
        if n_vp == 1:
            entry["note"] = "single_vp_last_is_max"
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
    for f in NUM_FEATS:
        col = {}
        for grp in ("BAD", "OK"):
            vals = [r[f] for r in by[grp] if r.get(f) is not None]
            col[grp] = {"n": len(vals), "mean": mean(vals), "median": med(vals)}
        d_rows = [(r, r[own_key]) for r in rows if r.get(f) is not None and r[own_key] is not None]
        out["rank_vs_label"][f] = spearman([r[f] for r, _ in d_rows], [c for _, c in d_rows]) if len(d_rows) >= 3 else None
        out["feature"][f] = col
    for f in BOOL_FEATS:
        col = {}
        for grp in ("BAD", "OK"):
            vals = [r[f] for r in by[grp] if r.get(f) is not None]
            n = len(vals)
            col[grp] = {"n": n, "true": sum(1 for v in vals if v is True),
                        "ratio": (sum(1 for v in vals if v is True) / n) if n else None}
        out["feature"][f] = col
    return out


def main():
    result = {"carriers": {}, "cross": {}}
    for tag, f in FILES.items():
        recs = load(f)
        rows, excluded = build_rows(recs)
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
    for f in ("last_value",):
        x1 = [r61[q].get(f) for q in paired if r61[q].get(f) is not None]
        x2 = [r62[q].get(f) for q in paired if r62[q].get(f) is not None]
        qids = [q for q in paired if r61[q].get(f) is not None and r62[q].get(f) is not None]
        cross[f + "_pearson"] = pearson(x1, x2)
        cross[f + "_spearman"] = spearman(x1, x2)
        cross[f + "_diff_qids"] = [q for q in qids if r61[q][f] != r62[q][f]]
    result["cross"] = cross
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p895_lastvp_value_rank.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "n_q", s["n_q"], "excluded", result["carriers"][tag]["excluded"])
        for f in NUM_FEATS:
            print(" ", f, "BAD", s["feature"][f]["BAD"], "OK", s["feature"][f]["OK"],
                  "rank", s["rank_vs_label"][f])
        for f in BOOL_FEATS:
            print(" ", f, s["feature"][f])
    print("cross", cross)


if __name__ == "__main__":
    main()
