#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p766 判据 815 核查：同一个位置不许计两次。
数据源：p762_value_points.jsonl (v4 旧链重放, replay=True)、p761_value_points.jsonl (v3)。
核查三件事：
  A. v3/v4 样本 qid 是否同一批；
  B. v4 内部同一位置 (tok,line) / 同一 tok / 同一 value 是否被计两次；
  C. 样本级 n 与点数 n_vp 分层：新口径只用 v4，v3 不进样本 n；有特征/无特征单列。
不花 API，纯静态读 jsonl。
"""
import json, os, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

def load(fn):
    out = []
    with open(os.path.join(BASE, fn)) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

v4 = load("p762_value_points.jsonl")
v3 = load("p761_value_points.jsonl")

print("=" * 60)
print("A. 样本集合对齐")
q4 = {d["qid"] for d in v4}
q3 = {d["qid"] for d in v3}
print("v4 n=%d  v3 n=%d" % (len(v4), len(v3)))
print("qid 集合相同:", q4 == q3, "| 仅v4:", sorted(q4 - q3), "| 仅v3:", sorted(q3 - q4))

print("=" * 60)
print("B. v4 内部同位置重复检查（判据815：同位置不许计两次）")
dup_pos = []   # (tok,line) 重复
dup_tok = []   # 同 tok 重复（line 不同）
dup_val = []   # 同 value 重复
for d in v4:
    vp = d["vp"]
    pairs = [(x["tok"], x["line"]) for x in vp]
    toks = [x["tok"] for x in vp]
    vals = [x["value"] for x in vp]
    if len(pairs) != len(set(pairs)):
        dup_pos.append((d["qid"], [p for p, c in collections.Counter(pairs).items() if c > 1]))
    if len(toks) != len(set(toks)):
        dup_tok.append((d["qid"], [t for t, c in collections.Counter(toks).items() if c > 1]))
    if len(vals) != len(set(vals)):
        dup_val.append((d["qid"], [v for v, c in collections.Counter(vals).items() if c > 1]))
print("(tok,line) 重复:", dup_pos if dup_pos else "无")
print("同 tok 重复(line异):", dup_tok if dup_tok else "无")
print("同 value 重复:", dup_val if dup_val else "无")

# 逐条列 v4 有特征链的位置清单，便于人工复核
print("-" * 60)
print("v4 逐条位置清单（tok/line/value）：")
for d in sorted(v4, key=lambda x: x["qid"]):
    vp = d["vp"]
    if not vp:
        print("  q%d  v4_label=%s  n_vp=0 无特征" % (d["qid"], d.get("v4_label")))
        continue
    pos = [(x["tok"], x["line"], x["value"]) for x in vp]
    print("  q%d  v4_label=%s  n_vp=%d  %s" % (d["qid"], d.get("v4_label"), d["n_vp"], pos))

print("=" * 60)
print("C. 样本级 n 与点数分层（新口径只用 v4）")
grp = collections.defaultdict(lambda: {"chains": 0, "vp": 0, "ids": []})
nofeet = []
for d in v4:
    lab = d.get("v4_label") or d.get("label")
    if d["n_vp"] > 0:
        g = grp[lab]
        g["chains"] += 1
        g["vp"] += d["n_vp"]
        g["ids"].append(d["qid"])
    else:
        nofeat.append((d["qid"], lab, d.get("model_final"), d.get("gold_final")))
for lab, g in sorted(grp.items()):
    print("  %s: 样本链 n=%d  落值点合计=%d  qid=%s" % (lab, g["chains"], g["vp"], sorted(g["ids"])))
print("  无特征链:", nofeat)
print("  样本链合计(有特征+无特征):", sum(g["chains"] for g in grp.values()) + len(nofeet))

print("=" * 60)
print("D. v3 vs v4 有特征集合重叠（旧版不进新口径 n）")
f3 = {d["qid"] for d in v3 if d["n_vp"] > 0}
f4 = {d["qid"] for d in v4 if d["n_vp"] > 0}
print("v3 有特征 n=%d  v4 有特征 n=%d  交集=%s" % (len(f3), len(f4), sorted(f3 & f4)))
print("仅 v3 有特征:", sorted(f3 - f4), " 仅 v4 有特征:", sorted(f4 - f3))
print("口径纪律: 新口径组均值只取 v4 replay；v3 特征仅留作对照，不并入样本 n。")
