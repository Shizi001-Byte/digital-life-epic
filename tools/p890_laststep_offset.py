#!/usr/bin/env python3
# p890 last-step clue offset from within-question mean census
# 末步线索相对题内均值的偏移（last-mean）与标准化偏移 z_last，按对错标签分组对照；
# 偏警方向：ent 高=警，top1_p 低=警，dlp=digit_lp_mean 低=警。
# 纯代码侧统计，无正则、无 re。
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
DLP = "digit_lp_mean"
CLUES = ["ent", "top1_p", DLP]
# alarm direction: +1 means higher value alarms, -1 means lower value alarms
ALARM_DIR = {"ent": 1, "top1_p": -1, DLP: -1}


def load(f):
    p = os.path.join(REP, f)
    out = []
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out


def finite(x):
    return x is not None and isinstance(x, (int, float)) and not isinstance(x, bool) \
        and x == x and x not in (float("inf"), float("-inf"))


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
    # ascending ranks with ties averaged; returns list aligned to vals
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


def analyze(recs):
    rows = []
    excluded = []
    for rec in recs:
        vp = rec["vp"]
        qid = rec["qid"]
        if len(vp) < 3:
            excluded.append({"qid": qid, "reason": "n_vp<3"})
            continue
        vp = sorted(vp, key=lambda v: (v.get("line", 0), v.get("tok", 0)))
        vals = {}
        ok = True
        for c in CLUES:
            seq = [v[c] for v in vp]
            if not all(finite(x) for x in seq):
                ok = False
                break
            vals[c] = seq
        if not ok:
            excluded.append({"qid": qid, "reason": "non-finite"})
            continue
        entry = {"qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"), "n": len(vp)}
        entry["clue"] = {}
        for c in CLUES:
            seq = vals[c]
            m = mean(seq)
            last = seq[-1]
            delta = last - m
            sd = statistics.stdev(seq) if len(seq) >= 2 else 0.0
            z_last = (last - m) / sd if sd > 1e-12 else None
            tilt = ALARM_DIR[c] * delta  # >0 means last step more alarming than mean
            entry["clue"][c] = {
                "last": last,
                "mean": m,
                "delta": delta,
                "z_last": z_last,
                "alarm_tilt": bool(tilt > 1e-12),
                "alarm_tilt_zero": bool(abs(tilt) <= 1e-12),
            }
        rows.append(entry)
    return rows, excluded


def summarize(rows, own_key):
    n_q = len(rows)
    labels = [code(r[own_key]) for r in rows]
    by = {"BAD": [], "OK": []}
    for r, c in zip(rows, labels):
        if c == 1:
            by["BAD"].append(r)
        elif c == 0:
            by["OK"].append(r)
    out = {"n_q": n_q, "clue": {}, "rank_vs_label": {}}
    for c in CLUES:
        col = {}
        for grp in ("BAD", "OK"):
            g = by[grp]
            col[grp] = {
                "n": len(g),
                "mean_delta": mean([r["clue"][c]["delta"] for r in g]),
                "median_delta": med([r["clue"][c]["delta"] for r in g]),
                "mean_z_last": mean([r["clue"][c]["z_last"] for r in g if r["clue"][c]["z_last"] is not None]),
                "median_z_last": med([r["clue"][c]["z_last"] for r in g if r["clue"][c]["z_last"] is not None]),
                "alarm_tilt_rate": mean([1 if r["clue"][c]["alarm_tilt"] else 0 for r in g]),
            }
        # rank correlation: question-level delta / z_last vs label
        d_rows = [(r, lab) for r, lab in zip(rows, labels) if lab is not None]
        if len(d_rows) >= 3:
            out["rank_vs_label"][c] = {
                "spearman_delta": spearman([r["clue"][c]["delta"] for r, _ in d_rows],
                                           [lab for _, lab in d_rows]),
                "spearman_z_last": spearman([r["clue"][c]["z_last"] for r, _ in d_rows if r["clue"][c]["z_last"] is not None],
                                             [lab for r, lab in d_rows if r["clue"][c]["z_last"] is not None]),
            }
        col["all"] = {
            "mean_delta": mean([r["clue"][c]["delta"] for r in rows]),
            "median_delta": med([r["clue"][c]["delta"] for r in rows]),
            "mean_z_last": mean([r["clue"][c]["z_last"] for r in rows if r["clue"][c]["z_last"] is not None]),
            "alarm_tilt_rate": mean([1 if r["clue"][c]["alarm_tilt"] else 0 for r in rows]),
        }
        out["clue"][c] = col
    return out


def main():
    result = {"carriers": {}}
    for tag, f in FILES.items():
        recs = load(f)
        rows, excluded = analyze(recs)
        own = "label" if tag == "p761" else "v4_label"
        result["carriers"][tag] = {
            "own_label": own,
            "summary": summarize(rows, own),
            "excluded": excluded,
            "rows": rows,
        }
    # cross-carrier paired on qid
    r61 = {r["qid"]: r for r in result["carriers"]["p761"]["rows"]}
    r62 = {r["qid"]: r for r in result["carriers"]["p762"]["rows"]}
    paired = sorted(set(r61) & set(r62))
    cross = {"n_paired": len(paired), "clue": {}}
    for c in CLUES:
        delta_sign = sum(1 for q in paired if (r61[q]["clue"][c]["delta"] > 0) == (r62[q]["clue"][c]["delta"] > 0))
        z_a = [q for q in paired if r61[q]["clue"][c]["z_last"] is not None and r62[q]["clue"][c]["z_last"] is not None]
        z_match = None
        if z_a:
            z_match = sum(1 for q in z_a if (r61[q]["clue"][c]["z_last"] > 0) == (r62[q]["clue"][c]["z_last"] > 0))
        tilt_match = sum(1 for q in paired if r61[q]["clue"][c]["alarm_tilt"] == r62[q]["clue"][c]["alarm_tilt"])
        cross["clue"][c] = {
            "delta_sign_match": {"match": delta_sign, "qids": paired},
            "z_sign_match": {"match": z_match, "n": len(z_a)},
            "alarm_tilt_match": {"match": tilt_match},
        }
    result["cross"] = cross
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p890_laststep_offset.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    print("p761 n", len(result["carriers"]["p761"]["rows"]),
          "p762 n", len(result["carriers"]["p762"]["rows"]),
          "paired", len(paired))
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "n_q", s["n_q"])
        for c in CLUES:
            print(" ", c, "BAD", {k: round(v, 3) if isinstance(v, float) else v for k, v in s["clue"][c]["BAD"].items()},
                  "OK", {k: round(v, 3) if isinstance(v, float) else v for k, v in s["clue"][c]["OK"].items()})
            print("   rank", s["rank_vs_label"].get(c))


if __name__ == "__main__":
    main()
