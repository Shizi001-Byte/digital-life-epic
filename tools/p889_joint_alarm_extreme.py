#!/usr/bin/env python3
# p889 joint-alarm at extreme point census
# 三线索极值点是否落在同一点；在 ent 峰点上另两线索是否同时偏警。
# 纯代码侧统计，无正则。clues: ent(max), top1_p(min), dlp=digit_lp_mean(min).
import json, os, statistics

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
DLP = "digit_lp_mean"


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


def extreme_idx(vals, mode):
    # mode 'max' / 'min'; tie -> first occurrence; non-finite skipped
    cand = [(i, v) for i, v in enumerate(vals) if finite(v)]
    if not cand:
        return None
    if mode == "max":
        return max(cand, key=lambda t: t[1])[0]
    return min(cand, key=lambda t: t[1])[0]


def rank_pct(vals, idx):
    # ascending rank percentile with ties averaged; low percentile = low value
    n = len(vals)
    if n < 2:
        return None
    target = vals[idx]
    ordered = sorted(range(n), key=lambda i: vals[i])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[ordered[j + 1]] == vals[ordered[i]]:
            j += 1
        avg = (i + j) / 2.0
        for k in range(i, j + 1):
            ranks[ordered[k]] = avg
        i = j + 1
    return ranks[idx] / (n - 1)


def code(lab):
    if lab == "BAD":
        return 1
    if lab == "OK":
        return 0
    return None


def analyze(recs):
    rows = []
    excluded = []
    for rec in recs:
        vp = rec["vp"]
        qid = rec["qid"]
        if len(vp) < 3:
            excluded.append({"qid": qid, "reason": "n_vp<3"})
            continue
        ent = [v["ent"] for v in vp]
        tp = [v["top1_p"] for v in vp]
        dlp = [v[DLP] for v in vp]
        if not (all(finite(x) for x in ent) and all(finite(x) for x in tp) and all(finite(x) for x in dlp)):
            excluded.append({"qid": qid, "reason": "non-finite"})
            continue
        ie = extreme_idx(ent, "max")
        it = extreme_idx(tp, "min")
        id_ = extreme_idx(dlp, "min")
        if ie is None or it is None or id_ is None:
            excluded.append({"qid": qid, "reason": "extreme missing"})
            continue
        le, lt, ld = vp[ie]["line"], vp[it]["line"], vp[id_]["line"]
        same = [le == lt, le == ld, lt == ld]
        n_same = sum(same)
        if n_same == 3:
            agree = "all_same"
        elif n_same >= 1:
            agree = "two_same"
        else:
            agree = "all_diff"
        line_dist = {
            "e_t": abs(le - lt),
            "e_d": abs(le - ld),
            "t_d": abs(lt - ld),
        }
        # at ent peak: tp / dlp percentile (low = alarms)
        tp_pct_e = rank_pct(tp, ie)
        dlp_pct_e = rank_pct(dlp, ie)
        joint_e = None
        if tp_pct_e is not None and dlp_pct_e is not None:
            joint_e = bool(tp_pct_e <= 0.5 and dlp_pct_e <= 0.5)
        # at tp valley
        ent_pct_t = rank_pct(ent, it)
        dlp_pct_t = rank_pct(dlp, it)
        joint_t = None
        if ent_pct_t is not None and dlp_pct_t is not None:
            joint_t = bool(ent_pct_t >= 0.5 and dlp_pct_t <= 0.5)
        # at dlp valley
        ent_pct_d = rank_pct(ent, id_)
        tp_pct_d = rank_pct(tp, id_)
        joint_d = None
        if ent_pct_d is not None and tp_pct_d is not None:
            joint_d = bool(ent_pct_d >= 0.5 and tp_pct_d <= 0.5)
        rows.append({
            "qid": qid,
            "label": rec.get("label"),
            "v4_label": rec.get("v4_label"),
            "n": len(vp),
            "lines": {"e": le, "t": lt, "d": ld},
            "agree": agree,
            "n_same_pair": n_same,
            "line_dist": line_dist,
            "at_ent_peak": {"tp_pct": tp_pct_e, "dlp_pct": dlp_pct_e, "joint_alarm": joint_e},
            "at_tp_valley": {"ent_pct": ent_pct_t, "dlp_pct": dlp_pct_t, "joint_alarm": joint_t},
            "at_dlp_valley": {"ent_pct": ent_pct_d, "tp_pct": tp_pct_d, "joint_alarm": joint_d},
        })
    return rows, excluded


def mean(xs):
    xs = list(xs)
    return statistics.mean(xs) if xs else None


def med(xs):
    xs = list(xs)
    return statistics.median(xs) if xs else None


def summarize(rows, own_key):
    n_q = len(rows)
    agree_dist = {}
    for r in rows:
        agree_dist[r["agree"]] = agree_dist.get(r["agree"], 0) + 1
    labels = [code(r[own_key]) for r in rows]
    by = {"BAD": [], "OK": []}
    for r, c in zip(rows, labels):
        if c == 1:
            by["BAD"].append(r)
        elif c == 0:
            by["OK"].append(r)
    out = {
        "n_q": n_q,
        "agree_dist": agree_dist,
        "median_line_dist": {
            "e_t": med([r["line_dist"]["e_t"] for r in rows]),
            "e_d": med([r["line_dist"]["e_d"] for r in rows]),
            "t_d": med([r["line_dist"]["t_d"] for r in rows]),
        },
        "mean_line_dist": {
            "e_t": mean([r["line_dist"]["e_t"] for r in rows]),
            "e_d": mean([r["line_dist"]["e_d"] for r in rows]),
            "t_d": mean([r["line_dist"]["t_d"] for r in rows]),
        },
        "joint_alarm_ent_peak_rate": mean([1 if r["at_ent_peak"]["joint_alarm"] else 0 for r in rows]),
    }
    for grp in ("BAD", "OK"):
        g = by[grp]
        out[grp] = {
            "n": len(g),
            "agree_dist": {a: sum(1 for r in g if r["agree"] == a) for a in ("all_same", "two_same", "all_diff")},
            "median_line_dist": {
                "e_t": med([r["line_dist"]["e_t"] for r in g]),
                "e_d": med([r["line_dist"]["e_d"] for r in g]),
                "t_d": med([r["line_dist"]["t_d"] for r in g]),
            },
            "joint_ent_peak": mean([1 if r["at_ent_peak"]["joint_alarm"] else 0 for r in g]),
        }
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
    # cross-carrier line agreement by clue, paired on qid present in both
    r61 = {r["qid"]: r for r in result["carriers"]["p761"]["rows"]}
    r62 = {r["qid"]: r for r in result["carriers"]["p762"]["rows"]}
    paired = sorted(set(r61) & set(r62))
    cross = {"n_paired": len(paired), "line_match": {}, "joint_match": {}}
    for clue in ("e", "t", "d"):
        match = sum(1 for q in paired if r61[q]["lines"][clue] == r62[q]["lines"][clue])
        cross["line_match"][clue] = {"match": match, "qids_mismatch": [q for q in paired if r61[q]["lines"][clue] != r62[q]["lines"][clue]]}
    cross["joint_ent_peak_match"] = {
        "match": sum(1 for q in paired if r61[q]["at_ent_peak"]["joint_alarm"] == r62[q]["at_ent_peak"]["joint_alarm"]),
    }
    result["cross"] = cross
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p889_joint_alarm_extreme.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print("written", out)
    print("p761 n", len(result["carriers"]["p761"]["rows"]),
          "p762 n", len(result["carriers"]["p762"]["rows"]),
          "paired", len(paired))
    for tag in ("p761", "p762"):
        s = result["carriers"][tag]["summary"]
        print(tag, "agree", s["agree_dist"],
              "med_dist", {k: round(v, 3) if v is not None else None for k, v in s["median_line_dist"].items()},
              "joint_ent", round(s["joint_alarm_ent_peak_rate"], 3))


if __name__ == "__main__":
    main()
