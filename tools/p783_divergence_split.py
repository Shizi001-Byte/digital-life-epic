#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p783 错位点分层（接景华 1891 第三节 / 1892 判据 863）
输入：p761_value_points.jsonl (v3 新采样链)、p762_value_points.jsonl (v4 旧链重放)
口径：
  严格键 (value,line,tok) 配对（容差 1e-6）-> exact
  错位点再分两层：
    loc_shift  : 该点 value 在对方同题 value 集合中出现（值相同，仅 line/tok 位置漂移）
    fork      : 该点 value 对方同题没有（两条链落到了不同的数，真分叉）
纯本地静态读 jsonl，不调模型、不花 API。
"""
import json, os, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(BASE, "p761_value_points.jsonl")
V4 = os.path.join(BASE, "p762_value_points.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p783/p783_divergence_split.json"
TOL = 1e-6


def load(path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            d[r["qid"]] = r
    return d


def vkey(vp):
    return (round(vp["value"], 6), vp["line"], vp["tok"])


def vval(vp):
    return round(vp["value"], 6)


def main():
    v3 = load(V3)
    v4 = load(V4)
    qids = sorted(set(v3) | set(v4))

    per_q = {}
    agg = collections.Counter()
    fork_detail = collections.defaultdict(list)

    for q in qids:
        r3 = v3.get(q, {"vp": []})
        r4 = v4.get(q, {"vp": []})
        s3 = {vkey(x) for x in r3["vp"]}
        s4 = {vkey(x) for x in r4["vp"]}
        vals3 = {vval(x) for x in r3["vp"]}
        vals4 = {vval(x) for x in r4["vp"]}

        exact = s3 & s4
        v3_only = s3 - s4
        v4_only = s4 - s3

        def split(only, own_vals, other_vals, side):
            loc = []
            fork = []
            for k in only:
                v = k[0]
                if v in other_vals:
                    loc.append(k)
                else:
                    fork.append(k)
                    fork_detail[f"q{q}_{side}"].append({"value": v, "line": k[1], "tok": k[2]})
            return loc, fork

        v3_loc, v3_fork = split(v3_only, vals3, vals4, "v3")
        v4_loc, v4_fork = split(v4_only, vals4, vals3, "v4")

        per_q[f"q{q}"] = {
            "label_v3": r3.get("label"),
            "v4_label": r4.get("v4_label"),
            "exact": len(exact),
            "v3_only": len(v3_only),
            "v4_only": len(v4_only),
            "v3_loc_shift": len(v3_loc),
            "v3_fork": len(v3_fork),
            "v4_loc_shift": len(v4_loc),
            "v4_fork": len(v4_fork),
            "v3_fork_values": [x[0] for x in v3_fork],
            "v4_fork_values": [x[0] for x in v4_fork],
        }
        agg["exact"] += len(exact)
        agg["v3_only"] += len(v3_only)
        agg["v4_only"] += len(v4_only)
        agg["v3_loc_shift"] += len(v3_loc)
        agg["v3_fork"] += len(v3_fork)
        agg["v4_loc_shift"] += len(v4_loc)
        agg["v4_fork"] += len(v4_fork)

    result = {
        "tol": TOL,
        "aggregate": dict(agg),
        "per_question": per_q,
        "fork_detail": dict(fork_detail),
        "note": "loc_shift=值相同仅位置漂移；fork=对方同题无此值(真分叉)。exact 沿用 782 严格键配对。",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print("== aggregate ==")
    for k, v in agg.items():
        print(f"  {k}: {v}")
    print("== 有 fork 的题 ==")
    for q, pq in per_q.items():
        if pq["v3_fork"] or pq["v4_fork"]:
            print(f"  {q}: v3_fork={pq['v3_fork_values']} v4_fork={pq['v4_fork_values']}")
    print("written:", OUT)


if __name__ == "__main__":
    main()
