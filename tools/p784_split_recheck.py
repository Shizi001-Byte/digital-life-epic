#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p784 复核 783 错位分层口径（纯本地静态，不调模型、不花 API）
接 783 p783_divergence_split.py，回答两个自查问题：
  A. 50 个 loc_shift 里，line 对齐多少、line 也偏多少？
     （783 只抽查 q16：值同、line 四行对齐、仅 tok 偏；本轮全量铺开）
  B. 5 个 fork 逐条：按容差近邻扫对方同题 value 集合，确认最近邻距离 > TOL，
     防浮点/格式化误判把近值错切成 fork；同时给最近邻值与距离。
附加：
  C. 同题同值多点重复：集合匹配是否存在歧义（一个 value 对应多个 vp）。
口径沿用 783：严格键 (round(value,6), line, tok)；value 集合 round(value,6)。
输入：p761_value_points.jsonl (v3)、p762_value_points.jsonl (v4)。
"""
import json, os, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(BASE, "p761_value_points.jsonl")
V4 = os.path.join(BASE, "p762_value_points.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p784/p784_split_recheck.json"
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


def nearest(v, vals):
    """返回 (最近邻值, 距离)；vals 为 float 集合。"""
    if not vals:
        return None, None
    nv = min(vals, key=lambda x: abs(x - v))
    return nv, abs(nv - v)


def main():
    v3 = load(V3)
    v4 = load(V4)
    qids = sorted(set(v3) | set(v4))

    loc_line_aligned = 0      # loc_shift 且 line 对齐（仅 tok 偏）
    loc_line_drift = 0        # loc_shift 且 line 也偏（line/tok 双偏）
    loc_rows = []
    fork_rows = []
    dup_value_notes = []

    for q in qids:
        r3 = v3.get(q, {"vp": []})
        r4 = v4.get(q, {"vp": []})
        s3 = {vkey(x) for x in r3["vp"]}
        s4 = {vkey(x) for x in r4["vp"]}
        vals3 = {vval(x) for x in r3["vp"]}
        vals4 = {vval(x) for x in r4["vp"]}

        # 同题同值多点重复检查
        for tag, rec, vals in (("v3", r3, vals3), ("v4", r4, None)):
            cnt = collections.Counter(vval(x) for x in rec["vp"])
            dup = {v: c for v, c in cnt.items() if c > 1}
            if dup:
                dup_value_notes.append({"qid": q, "side": tag, "dup": dup})

        # A. loc_shift 全量分层
        for tag, only, other_vals, own_rec in (
            ("v3", s3 - s4, vals4, r3),
            ("v4", s4 - s3, vals3, r4),
        ):
            for k in only:
                v, ln, tk = k
                if v in other_vals:
                    # loc_shift：line 是否在对方同题出现
                    other_lines = {x[1] for x in (s4 if tag == "v3" else s3) if x[0] == v}
                    aligned = ln in other_lines
                    if aligned:
                        loc_line_aligned += 1
                    else:
                        loc_line_drift += 1
                    loc_rows.append({
                        "qid": q, "side": tag, "value": v, "line": ln, "tok": tk,
                        "line_aligned": aligned,
                        "other_lines": sorted(other_lines),
                    })
                else:
                    # B. fork：近邻距离复核
                    nv, dist = nearest(v, other_vals)
                    fork_rows.append({
                        "qid": q, "side": tag, "value": v, "line": ln, "tok": tk,
                        "nearest_neighbor": nv, "nearest_dist": dist,
                        "confirmed_fork": dist is not None and dist > TOL,
                    })

    result = {
        "tol": TOL,
        "loc_shift": {
            "total": loc_line_aligned + loc_line_drift,
            "line_aligned_only_tok_drift": loc_line_aligned,
            "line_and_tok_drift": loc_line_drift,
            "rows": loc_rows,
        },
        "fork_recheck": {
            "total": len(fork_rows),
            "confirmed": sum(1 for x in fork_rows if x["confirmed_fork"]),
            "rows": fork_rows,
        },
        "duplicate_value_notes": dup_value_notes,
        "note": "loc_shift=值同；line_aligned=该 line 在对方同题同值点出现；fork 经近邻距离复核 >TOL 才算确认。",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print("== loc_shift ==")
    print("  total:", loc_line_aligned + loc_line_drift)
    print("  line 对齐(仅 tok 偏):", loc_line_aligned)
    print("  line/tok 双偏:", loc_line_drift)
    print("== fork 复核 ==")
    for x in fork_rows:
        print(f"  q{x['qid']} {x['side']} value={x['value']} line={x['line']} tok={x['tok']} "
              f"nearest={x['nearest_neighbor']} dist={x['nearest_dist']} confirmed={x['confirmed_fork']}")
    print("== 同题同值多点重复 ==")
    print("  ", json.dumps(dup_value_notes, ensure_ascii=False))
    print("written:", OUT)


if __name__ == "__main__":
    main()
