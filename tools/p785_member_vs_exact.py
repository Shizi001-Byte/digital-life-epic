#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p785 接景华 1893 第四节反问：loc_shift 判定口径再收一层（纯本地静态，不调模型、不花 API）

反问要害：783/784 判 loc_shift 用的是「值在对方同题值集合里」（集合成员），
不是「同一行内逐点一一对应」。集合成员会把「行错位」误归成 tok 错位。
本轮回到原始 jsonl，对 784 的 50 个 loc 点逐条在对方同题、同 line 上做候选统计，分四档：

  L1 逐点可配  ：对方同 line 含 v，且同行候选数=1、同行同值恰好 1 个 → 可一一对应，tok 差才是纯 BPE 漂移
  L2 同行多候选：对方同 line 含 v，但同行候选数>1（多值/重复值），值在 line 集合里但归属未定
  L3 跨line重复：v 在对方出现在 >=2 个不同 line，line 归属靠集合成员，存在把别行的值配到本行的可能
  L0 行内无同值：对方同 line 不含 v（784 记为双偏 drift；本轮复核是否口径漏网）

另：复核 28 双偏点——对方同 line 是否存在同值（784 用同值 line 集合判定，此处看同行直配）。
口径沿用 784：round(value,6)；输入 p761(v3)/p762(v4)，参考 784 json 的 loc_rows。
"""
import json, os, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(BASE, "p761_value_points.jsonl")
V4 = os.path.join(BASE, "p762_value_points.jsonl")
PREV = "/home/user/Doubao/chats/38439031943973378/p784/p784_split_recheck.json"
OUT = "/home/user/Doubao/chats/38439031943973378/p785/p785_member_vs_exact.json"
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


def rv(v):
    return round(v, 6)


def tier(v, ln, other_rec):
    """返回 (档, 同行候选数, 同行同值次数, 同值出现line列表, 标记)。"""
    opp = [x for x in other_rec.get("vp", [])]
    same_line = [x for x in opp if x["line"] == ln]
    same_line_val = [x for x in same_line if abs(x["value"] - v) <= TOL]
    val_lines = sorted({x["line"] for x in opp if abs(x["value"] - v) <= TOL})
    n_line_cand = len(same_line)
    n_line_val = len(same_line_val)
    cross_line = len(val_lines) >= 2

    if n_line_val == 0:
        tag = "L0"
    elif n_line_cand == 1 and n_line_val == 1 and not cross_line:
        tag = "L1"
    elif cross_line:
        tag = "L3"
    else:
        tag = "L2"
    return tag, n_line_cand, n_line_val, val_lines, cross_line


def main():
    v3 = load(V3)
    v4 = load(V4)
    prev = json.load(open(PREV, encoding="utf-8"))

    rows = []
    counter = collections.Counter()
    for r in prev["loc_shift"]["rows"]:
        q = r["qid"]
        side = r["side"]
        v = r["value"]
        ln = r["line"]
        tk = r["tok"]
        own = v3 if side == "v3" else v4
        other = v4 if side == "v3" else v3
        tag, n_cand, n_val, val_lines, cross = tier(v, ln, other[q])
        counter[tag] += 1
        rows.append({
            "qid": q, "side": side, "value": v, "line": ln, "tok": tk,
            "tier": tag, "other_same_line_cand": n_cand,
            "other_same_line_val": n_val, "val_lines": val_lines,
            "cross_line_dup": cross,
            "line_aligned_784": r["line_aligned"],
        })

    # 双偏复核：784 记 drift 的点，对方同 line 是否含同值
    drift_recheck = []
    for r in rows:
        if not r["line_aligned_784"]:
            drift_recheck.append({
                "qid": r["qid"], "side": r["side"], "value": r["value"],
                "line": r["line"], "tier": r["tier"],
                "same_line_has_val": r["other_same_line_val"] > 0,
            })

    result = {
        "tol": TOL,
        "tier_counts": dict(counter),
        "tier_legend": {
            "L1": "逐点可配：同行唯一候选、同值唯一、不跨line重复，tok差=纯BPE漂移",
            "L2": "同行多候选：同行有多个候选值/重复值，值在line集合内但归属未定",
            "L3": "跨line重复：该值在对方多个line出现，line归属靠集合成员",
            "L0": "行内无同值：对方同行不含v（784记双偏drift）",
        },
        "rows": rows,
        "drift_recheck": drift_recheck,
        "drift_same_line_has_val": sum(1 for x in drift_recheck if x["same_line_has_val"]),
        "note": "集合成员判定 ≠ 逐点对应；L1 才可把 tok 差归为 BPE 漂移，L2/L3 归属挂起，L0 为行结构分叉。",
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    print("== 档位计数 ==")
    for k in ("L1", "L2", "L3", "L0"):
        print(f"  {k}: {counter[k]}")
    print("== 非 L1 明细 ==")
    for x in rows:
        if x["tier"] != "L1":
            print(f"  {x['tier']} q{x['qid']} {x['side']} v={x['value']} line={x['line']} "
                  f"同行候选={x['other_same_line_cand']} 同行同值={x['other_same_line_val']} "
                  f"val_lines={x['val_lines']} cross={x['cross_line_dup']}")
    print("== 双偏复核：同行含同值的 ==", result["drift_same_line_has_val"], "/", len(drift_recheck))
    print("written:", OUT)


if __name__ == "__main__":
    main()
