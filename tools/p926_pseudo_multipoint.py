#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""p926 题内「同物两半」伪多点结构静态普查（题级，两载体）。

背景对照：景华走廊 2032 验尺子，差异最大的 5% 段里「多出来的」38% 是同一个字
被 OCR 拆成两半（拆字膨胀，字数膨胀内容没多）。本层在落盘 vp 上做同型静态普查：
题内相邻落值点中，有多少比例被判为「同一物的两半」（伪多点）。

判定口径（代码侧，固定筛子，非判据）：相邻点对 (vps[i], vps[i+1])，按 (line,tok) 升序。
  coord_dup  : line、tok 都相同（坐标重复）。
  value_dup  : value 容差 1e-9 相同（同一中间量重复采到）。
  clue_close : 三线索在两载体各自全样本 z 基线下，z 差绝对值都 <= EPS（固定筛子 0.3）。
  n_pseudo   : 上述三类去重并集。
伪多点是筛子口径，不构成「同一物」的最终判据（同景华负面结果：段形态只能当筛子）。

纳入 v4_label 可判（BAD/OK）；三线索槽都有限才纳入。题级分组报 n/mean/median/
mean_diff/Cohen's d；跨载体按 qid 配对 ratio_pseudo 相等数。非有限跳过；不扫阈值、
不做显著性推断。本层只做伪多点结构普查，不判值层面判别力。
"""

import json
import math
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CARRIERS = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
EPS = 0.3
TOL = 1e-9


def load_rows(fname):
    rows = []
    with open(os.path.join(REPORTS, fname), encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def z_baseline(rows):
    pool = {c: [] for c in CLUES}
    for r in rows:
        for v in r["vp"]:
            for c in CLUES:
                if isinstance(v[c], float) and math.isfinite(v[c]):
                    pool[c].append(v[c])
    mu = {c: statistics.mean(pool[c]) for c in CLUES}
    sd = {c: statistics.stdev(pool[c]) for c in CLUES}
    return mu, sd


def zval(v, c, mu, sd):
    return (v[c] - mu[c]) / sd[c]


def pseudo_pair(a, b, mu, sd):
    coord_dup = (a["line"] == b["line"] and a["tok"] == b["tok"])
    va = a.get("value")
    vb = b.get("value")
    val_dup = (
        isinstance(va, float)
        and isinstance(vb, float)
        and math.isfinite(va)
        and math.isfinite(vb)
        and math.isclose(va, vb, rel_tol=TOL, abs_tol=TOL)
    )
    close = True
    for c in CLUES:
        if abs(zval(b, c, mu, sd) - zval(a, c, mu, sd)) > EPS:
            close = False
            break
    pseudo = coord_dup or val_dup or close
    return pseudo, coord_dup, val_dup, close


def per_q(rows, mu, sd):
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
            "n_adj": 0,
            "n_coord": 0,
            "n_val": 0,
            "n_close": 0,
            "n_pseudo": 0,
            "ratio_pseudo": None,
            "n_pseudo_points": 0,
            "point_pseudo_ratio": None,
        }
        if n >= 2:
            pseudo_idx = set()
            n_adj = 0
            n_coord = 0
            n_val = 0
            n_close = 0
            n_pseudo = 0
            for i in range(n - 1):
                p, cd, vd, cl = pseudo_pair(vps[i], vps[i + 1], mu, sd)
                n_adj += 1
                n_coord += int(cd)
                n_val += int(vd)
                n_close += int(cl)
                if p:
                    n_pseudo += 1
                    pseudo_idx.add(i)
                    pseudo_idx.add(i + 1)
            rec["n_adj"] = n_adj
            rec["n_coord"] = n_coord
            rec["n_val"] = n_val
            rec["n_close"] = n_close
            rec["n_pseudo"] = n_pseudo
            rec["ratio_pseudo"] = n_pseudo / n_adj
            rec["n_pseudo_points"] = len(pseudo_idx)
            rec["point_pseudo_ratio"] = len(pseudo_idx) / n
        out[qid] = rec
    return out


def group_stats(recs):
    bad = [r for r in recs if r["label"] == "BAD"]
    ok = [r for r in recs if r["label"] == "OK"]
    feats = ["ratio_pseudo", "point_pseudo_ratio", "n_pseudo", "n_adj"]
    res = {"BAD": {"n": len(bad)}, "OK": {"n": len(ok)}}
    for grp, g in (("BAD", bad), ("OK", ok)):
        for f in feats:
            vals = [r[f] for r in g if r[f] is not None]
            res[grp][f] = {
                "mean": statistics.mean(vals) if vals else None,
                "median": statistics.median(vals) if vals else None,
            }
    diff = {}
    d = {}
    for f in feats:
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
    keys = ["ratio_pseudo", "point_pseudo_ratio", "n_pseudo", "n_adj"]
    paired = 0
    equal = {k: 0 for k in keys}
    for qid in sorted(set(q1) & set(q2)):
        if q1[qid]["label"] != q2[qid]["label"]:
            continue
        paired += 1
        for k in keys:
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
        mu, sd = z_baseline(rows)
        qs[tag] = per_q(rows, mu, sd)
    report = {
        "epsilon": EPS,
        "clues": CLUES,
        "carriers": {},
    }
    for tag, q in qs.items():
        report["carriers"][tag] = {
            "group": group_stats(list(q.values())),
            "questions": {str(k): v for k, v in sorted(q.items())},
        }
    report["cross_carrier"] = cross_carrier(qs["p761"], qs["p762"])
    out = os.path.join(REPORTS, "p926_pseudo_multipoint.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
    print("written", out)
    for tag in CARRIERS:
        g = report["carriers"][tag]["group"]
        print(tag, "BAD", g["BAD"]["n"], "OK", g["OK"]["n"],
              "ratio mean B/O",
              round(g["BAD"]["ratio_pseudo"]["mean"], 4) if g["BAD"]["ratio_pseudo"]["mean"] is not None else None,
              round(g["OK"]["ratio_pseudo"]["mean"], 4) if g["OK"]["ratio_pseudo"]["mean"] is not None else None,
              "d", round(g["cohens_d"]["ratio_pseudo"], 4) if g["cohens_d"]["ratio_pseudo"] is not None else None)
    print("cross", report["cross_carrier"]["paired"], report["cross_carrier"]["equal"])


if __name__ == "__main__":
    main()
