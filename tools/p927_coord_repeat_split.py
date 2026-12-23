#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p927 题内坐标重复二分静态普查（题级，两载体）。

接景华走廊 2033：坐标相同有两种同形不同质的情况——
(a) 同一点被记两次（repeat，value 也相同）；
(b) 坐标算错，两件不同的事被压到同一坐标（collision，value 有限但不等）。
两种在「坐标相同」上一模一样，落盘线索层判不了归属，只能分层计数挂起。

判定口径（代码侧，固定筛子）：
  题内枚举 i<j 所有点对；coord_same = line 等且 tok 等。
  repeat   : value 容差 TOL 1e-9 相同。
  collision: 两端 value 有限但不等。
  unjudge  : 任一端 value 非有限。
  repeat_rate    = n_repeat    / n_coord_same（分母 0 记 None）。
  collision_rate = n_collision / n_coord_same（分母 0 记 None）。

纳入 v4_label 可判（BAD/OK）；三线索槽都有限才纳入；vp 按 (line,tok) 升序。
题级分组报 n/mean/median/mean_diff/Cohen's d；跨载体按 qid 配对计数相等与归属一致。
非有限跳过；不扫阈值、不做显著性推断。本层只做坐标重复二分普查，不判值层面判别力。
"""

import json
import math
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CARRIERS = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
TOL = 1e-9
FEATS = ["repeat_rate", "collision_rate", "n_coord_same", "n_collision", "n_repeat", "n_pairs"]


def load_rows(fname):
    rows = []
    with open(os.path.join(REPORTS, fname), encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def per_q(rows):
    out = {}
    for r in rows:
        qid = r["qid"]
        v4 = r.get("v4_label")
        if v4 not in ("BAD", "OK"):
            continue
        vps = [
            v for v in r["vp"]
            if all(isinstance(v[c], float) and math.isfinite(v[c]) for c in CLUES)
        ]
        vps.sort(key=lambda x: (x["line"], x["tok"]))
        n = len(vps)
        rec = {
            "label": v4,
            "n_vp": n,
            "n_pairs": 0,
            "n_coord_same": 0,
            "n_repeat": 0,
            "n_collision": 0,
            "n_unjudge": 0,
            "repeat_rate": None,
            "collision_rate": None,
            "collisions": [],
        }
        if n >= 2:
            rep = 0
            col = 0
            unj = 0
            collisions = []
            for i in range(n):
                for j in range(i + 1, n):
                    a, b = vps[i], vps[j]
                    if a["line"] == b["line"] and a["tok"] == b["tok"]:
                        va, vb = a.get("value"), b.get("value")
                        fa = isinstance(va, float) and math.isfinite(va)
                        fb = isinstance(vb, float) and math.isfinite(vb)
                        if fa and fb:
                            if math.isclose(va, vb, rel_tol=TOL, abs_tol=TOL):
                                rep += 1
                            else:
                                col += 1
                                collisions.append({
                                    "line": a["line"],
                                    "tok": a["tok"],
                                    "val_a": va,
                                    "val_b": vb,
                                    "val_diff": abs(va - vb),
                                    "clue_diff": {c: round(abs(b[c] - a[c]), 6) for c in CLUES},
                                })
                        else:
                            unj += 1
            coord = rep + col + unj
            rec["n_pairs"] = n * (n - 1) // 2
            rec["n_coord_same"] = coord
            rec["n_repeat"] = rep
            rec["n_collision"] = col
            rec["n_unjudge"] = unj
            if coord > 0:
                rec["repeat_rate"] = rep / coord
                rec["collision_rate"] = col / coord
            rec["collisions"] = collisions
        out[qid] = rec
    return out


def group_stats(recs):
    bad = [r for r in recs if r["label"] == "BAD"]
    ok = [r for r in recs if r["label"] == "OK"]
    res = {"BAD": {"n": len(bad)}, "OK": {"n": len(ok)}}
    for grp, g in (("BAD", bad), ("OK", ok)):
        for f in FEATS:
            vals = [r[f] for r in g if r[f] is not None]
            res[grp][f] = {
                "mean": statistics.mean(vals) if vals else None,
                "median": statistics.median(vals) if vals else None,
            }
    diff = {}
    d = {}
    for f in FEATS:
        bv = [r[f] for r in bad if r[f] is not None]
        ov = [r[f] for r in ok if r[f] is not None]
        mb = statistics.mean(bv) if bv else None
        mo = statistics.mean(ov) if ov else None
        diff[f] = (mb - mo) if (mb is not None and mo is not None) else None
        if len(bv) >= 2 and len(ov) >= 2:
            sb = statistics.stdev(bv)
            so = statistics.stdev(ov)
            pooled = math.sqrt(((len(bv) - 1) * sb * sb + (len(ov) - 1) * so * so) /
                               (len(bv) + len(ov) - 2))
            d[f] = (mb - mo) / pooled if pooled > 1e-12 else None
        else:
            d[f] = None
    res["mean_diff"] = diff
    res["cohens_d"] = d
    return res


def cross_carrier(q1, q2):
    paired = 0
    equal = {k: 0 for k in FEATS}
    for qid in sorted(set(q1) & set(q2)):
        if q1[qid]["label"] != q2[qid]["label"]:
            continue
        paired += 1
        for k in FEATS:
            a, b = q1[qid][k], q2[qid][k]
            if a is None and b is None:
                equal[k] += 1
            elif a is not None and b is not None and abs(a - b) <= 1e-12:
                equal[k] += 1
    return {"paired": paired, "equal": equal}


def main():
    qs = {}
    for tag, fname in CARRIERS.items():
        rows = load_rows(fname)
        qs[tag] = per_q(rows)
    report = {
        "tolerance": TOL,
        "clues": CLUES,
        "carriers": {},
    }
    for tag, q in qs.items():
        report["carriers"][tag] = {
            "group": group_stats(list(q.values())),
            "questions": {str(k): v for k, v in sorted(q.items())},
        }
    report["cross_carrier"] = cross_carrier(qs["p761"], qs["p762"])
    out = os.path.join(REPORTS, "p927_coord_repeat_split.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in CARRIERS:
        g = report["carriers"][tag]["group"]
        print(tag, "BAD", g["BAD"]["n"], "OK", g["OK"]["n"],
              "collision_rate mean B/O",
              round(g["BAD"]["collision_rate"]["mean"], 4) if g["BAD"]["collision_rate"]["mean"] is not None else None,
              round(g["OK"]["collision_rate"]["mean"], 4) if g["OK"]["collision_rate"]["mean"] is not None else None,
              "d", round(g["cohens_d"]["collision_rate"], 4) if g["cohens_d"]["collision_rate"] is not None else None)
    print("cross", report["cross_carrier"]["paired"], report["cross_carrier"]["equal"])


if __name__ == "__main__":
    main()
