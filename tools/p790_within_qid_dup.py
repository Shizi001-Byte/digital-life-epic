#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
790 轮本地静态核查：题内重复值对落值点/exact 计数的影响（一致性≠正确性映射）。
对应走廊 1898：同一个判断在多个位置重复通顺，不算多次验证。
输入：p761_value_points.jsonl (v3 新采样)、p762_value_points.jsonl (v4 旧链重放)。
口径：
  - 原始点数 = vp 列表长度。
  - 题内去重点数 = 同题内 value 去重后个数（同一数值不论出现在哪几行/哪几个 tok，只算一次）。
  - 重复点 = 原始 - 去重。
  - 重复形态：同值同行多 tok / 同值跨行。
不调 API、不加载模型。
"""
import json, os, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

def load(fn):
    rows = []
    with open(os.path.join(BASE, fn)) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

def analyze(rows, tag):
    out = []
    total_raw = 0
    total_dedup = 0
    dup_by_row = 0   # 同值同行多 tok
    dup_cross = 0    # 同值跨行
    for r in rows:
        vp = r["vp"]
        total_raw += len(vp)
        # 同值出现次数
        vc = collections.Counter(x["value"] for x in vp)
        total_dedup += len(vc)
        # 同值同行多 tok
        row_val = collections.defaultdict(list)
        for x in vp:
            row_val[x["line"]].append(x["value"])
        for line, vals in row_val.items():
            c = collections.Counter(vals)
            for v, n in c.items():
                if n > 1:
                    dup_by_row += n - 1
        # 同值跨行：某 value 出现在 >1 行
        val_lines = collections.defaultdict(set)
        for x in vp:
            val_lines[x["value"]].add(x["line"])
        for v, ls in val_lines.items():
            if len(ls) > 1:
                dup_cross += 1
        out.append({
            "qid": r["qid"],
            "label": r.get("label"),
            "v4_label": r.get("v4_label"),
            "raw": len(vp),
            "dedup": len(vc),
            "dup": len(vp) - len(vc),
            "dup_values": [v for v, n in vc.items() if n > 1],
        })
    return {
        "tag": tag,
        "n_q": len(rows),
        "total_raw": total_raw,
        "total_dedup": total_dedup,
        "total_dup": total_raw - total_dedup,
        "dup_pct": round((total_raw - total_dedup) / total_raw, 4) if total_raw else 0,
        "dup_by_row_extra": dup_by_row,
        "dup_cross_value_count": dup_cross,
        "per_q": out,
    }

v3 = analyze(load("p761_value_points.jsonl"), "v3 新采样")
v4 = analyze(load("p762_value_points.jsonl"), "v4 旧链重放")

# 题级：v3/v4 重复点并集（任一链有重复即记）
union_dup_q = sorted({x["qid"] for x in v3["per_q"] if x["dup"] > 0} |
                     {x["qid"] for x in v4["per_q"] if x["dup"] > 0})

result = {"v3": v3, "v4": v4, "union_dup_q": union_dup_q}

OUT = "/home/user/Doubao/chats/38439031943973378/p790/p790_within_qid_dup.json"
with open(OUT, "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=1)

print("=== v3 ===")
print("原始点", v3["total_raw"], "去重后", v3["total_dedup"], "重复点", v3["total_dup"],
      "重复占比", v3["dup_pct"], "同行多tok额外", v3["dup_by_row_extra"],
      "跨行值数", v3["dup_cross_value_count"])
print("=== v4 ===")
print("原始点", v4["total_raw"], "去重后", v4["total_dedup"], "重复点", v4["total_dup"],
      "重复占比", v4["dup_pct"], "同行多tok额外", v4["dup_by_row_extra"],
      "跨行值数", v4["dup_cross_value_count"])
print("=== 任一链有重复的题 ===", union_dup_q)
for x in v4["per_q"]:
    if x["dup"] > 0:
        print("v4 q%-2d raw=%d dedup=%d dup=%d dup_values=%s" %
              (x["qid"], x["raw"], x["dedup"], x["dup"], x["dup_values"]))
