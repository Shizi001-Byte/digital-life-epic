#!/usr/bin/env python3
# p896 adjacent rhs diff sequence vs final-answer label census
# 相邻等式右值差分序列（右值链递推形态）对照末值对错静态普查。
# 按 line 升序取 vp 右值序列 vals，相邻差分 diffs[i]=vals[i+1]-vals[i]。
# 特征：
#   n_diff         相邻对数（=n_vp-1）
#   mean_diff     有符号差分均值
#   mean_abs_diff 差分绝对值均值
#   max_abs_diff  差分绝对值最大值
#   std_abs_diff  差分绝对值样本标准差（>=2 差分）
#   net_change    末值-首值（净方向）
#   sign_flip     相邻差分符号翻转次数（+/- 之间；平段不计）
#   mono_ratio    占多数方向（上/下）计数占比
#   rel_jump      max_abs_diff / (v_span+1e-12)
#   last_diff     最后一步差分
#   abs_growth    mean_abs_diff / (|mean(vals)|+1e-12) 相对步幅
# 口径：BAD=1 / OK=0 / UNJ 跳过；p761 用 label，p762 用 v4_label；
#       n_vp<2 单列 excluded（single_vp）；差分特征 None 跳过。
# 纯代码侧统计，无正则、无 re。
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
NUM_FEATS = ["n_diff", "mean_diff", "mean_abs_diff", "max_abs_diff", "std_abs_diff",
             "net_change", "sign_flip", "mono_ratio", "rel_jump", "last_diff", "abs_growth"]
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


def med(xs):
    xs = list(xs)
    return statistics.median(xs) if xs else None


def stdev(xs):
    xs = list(xs)
    return statistics.stdev(xs) if len(xs) >= 2 else None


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


def diff_features(vals):
    n = len(vals)
    if n < 2:
        return None
    diffs = [vals[i + 1] - vals[i] for i in range(n - 1)]
    absd = [abs(d) for d in diffs]
    vmax = max(vals)
    vmin = min(vals)
    vspan = vmax - vmin
    signs = []
    for d in diffs:
        if d > TOL:
            signs.append(1)
        elif d < -TOL:
            signs.append(-1)
        else:
            signs.append(0)
    up = sum(1 for s in signs if s == 1)
    down = sum(1 for s in signs if s == -1)
    n_diff = len(diffs)
    flip = 0
    prev = None
    for s in signs:
        if s == 0:
            continue
        if prev is not None and s != prev:
            flip += 1
        prev = s
    mono = max(up, down) / n_diff if n_diff else None
    mean_v = mean(vals)
    return {
        "n_diff": n_diff,
        "mean_diff": mean(diffs),
        "mean_abs_diff": mean(absd),
        "max_abs_diff": max(absd),
        "std_abs_diff": stdev(absd),
        "net_change": vals[-1] - vals[0],
        "sign_flip": flip,
        "mono_ratio": mono,
        "rel_jump": max(absd) / (vspan + TOL),
        "last_diff": diffs[-1],
        "abs_growth": mean(absd) / (abs(mean_v) + TOL),
    }


def build_rows(recs):
    rows = []
    excluded = []
    for rec in recs:
        qid = rec["qid"]
        vp = rec["vp"]
        n_vp = len(vp)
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
        feats = diff_features(vals)
        entry = {
            "qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"),
            "n_vp": n_vp,
            "code_label": code(rec.get("label")), "code_v4": code(rec.get("v4_label")),
        }
        if feats is None:
            excluded.append({"qid": qid, "reason": "single_vp"})
            entry["note"] = "single_vp"
        else:
            entry.update(feats)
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
    for f in ("mean_abs_diff", "net_change"):
        qids = [q for q in paired if r61[q].get(f) is not None and r62[q].get(f) is not None]
        x1 = [r61[q].get(f) for q in qids]
        x2 = [r62[q].get(f) for q in qids]
        cross[f + "_pearson"] = pearson(x1, x2)
        cross[f + "_spearman"] = spearman(x1, x2)
        cross[f + "_diff_qids"] = [q for q in qids if r61[q][f] != r62[q][f]]
    result["cross"] = cross
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p896_rhs_diff_sequence.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "n_q", s["n_q"], "excluded", result["carriers"][tag]["excluded"])
        for f in NUM_FEATS:
            print(" ", f, "BAD", s["feature"][f]["BAD"], "OK", s["feature"][f]["OK"],
                  "rank", s["rank_vs_label"][f])
    print("cross", cross)


if __name__ == "__main__":
    main()
