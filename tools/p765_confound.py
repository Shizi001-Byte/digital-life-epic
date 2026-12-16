#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p765_confound.py — 765 轮静态复核：位置线索是否被链长混杂(confound)
数据: p762_value_points.jsonl (v4 干净配对, replay) 与 p514_chains.jsonl (n_tok 链长)
分组: OK = v4_label OK 且 n_vp>0 (剔 q8 vp=0)
      BAD = v4_label BAD 且 n_vp>0 (剔 q11 UNJ 分数代码块)
只做静态读数, 不加载模型, 不调 API。
"""
import json, statistics as st, os

BASE = os.path.dirname(os.path.abspath(__file__))
REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

vp = [json.loads(l) for l in open(os.path.join(REP, "p762_value_points.jsonl"))]
ch = {x["qid"]: x for x in (json.loads(l) for l in open(os.path.join(REP, "p514_chains.jsonl")))}

groups = {"OK": [], "BAD": []}
for x in vp:
    if x["n_vp"] == 0:
        continue
    g = "OK" if x["v4_label"] == "OK" else "BAD"
    n_tok = ch[x["qid"]]["n_tok"]
    toks = [v["tok"] for v in x["vp"]]
    pos = [t / n_tok for t in toks]
    groups[g].append({
        "qid": x["qid"], "n_tok": n_tok, "n_vp": x["n_vp"],
        "tok_med": st.median(toks), "tok_max": max(toks),
        "pos_med": st.median(pos), "pos_max": max(pos),
        "pos_first": min(pos), "pos_last": max(pos),
    })

def med(v): return round(st.median(v), 4)
def mean(v): return round(st.mean(v), 4)

print("=== 样本 ===")
for g, rows in groups.items():
    print(g, "n=", len(rows), [r["qid"] for r in rows])

print("\n=== 链长 / 落值点数 / 位置 组级对比 (median) ===")
hdr = ["n_tok链长", "n_vp点数", "tok_med", "tok_max", "pos_med", "pos_max", "pos_first", "pos_last"]
print(f"{'量':<12}{'OK':>14}{'BAD':>14}{'Δ(BAD-OK)':>14}")
for k, label in zip(
    ["n_tok", "n_vp", "tok_med", "tok_max", "pos_med", "pos_max", "pos_first", "pos_last"], hdr):
    o = [r[k] for r in groups["OK"]]; b = [r[k] for r in groups["BAD"]]
    om, bm = med(o), med(b)
    d = round(bm - om, 4)
    print(f"{label:<12}{om:>14}{bm:>14}{d:>14}")

print("\n=== 逐条明细 ===")
for g, rows in groups.items():
    print("--", g)
    for r in rows:
        print(f"  q{r['qid']:<2} n_tok={r['n_tok']:<4} n_vp={r['n_vp']:<2} "
              f"tok_med={r['tok_med']:<5} tok_max={r['tok_max']:<5} "
              f"pos_med={r['pos_med']:<6} pos_max={r['pos_max']:<6} "
              f"pos_first={r['pos_first']:<6} pos_last={r['pos_last']:<6}")

# 链长混杂判定: 若 BAD 链长与 OK 接近, 位置偏后才是相对独立线索;
# 若 BAD 链明显更长/更短, 归一化位置仍需在扩池后控制链长复核。
print("\n=== 链长均值/中位 ===")
for g, rows in groups.items():
    print(g, "n_tok median=", med([r["n_tok"] for r in rows]),
          "mean=", mean([r["n_tok"] for r in rows]),
          "range=", (min(r["n_tok"] for r in rows), max(r["n_tok"] for r in rows)))
