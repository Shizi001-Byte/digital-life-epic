#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p795_tok_caliber_audit.py
开路者 795 轮 · 纯本地静态核查（不花 API、不加载模型）。

两件事：
1) 回读采集脚本确认 tok 口径（PIT-1789：位置字段自查前先回读采集脚本）。
   已人工核对 p761_collect_v3.py L113-133 / p762_collect_v4.py L119-138：
   - line：text 按 \n 切，1-indexed 行号；
   - tok：全局 BPE 下标（full=prompt+text 的 token 序列），不是行内位置；
     char_idx = off(行首字符偏移, 相对 text) + idx(行内字符位置)，
     cum 为 full 各 piece 字符长度累计和，searchsorted 定位覆盖字符的 token 下标；
   - 口径隐患：off 只累加 text 行，prompt 前缀字符长度未补偿进 char_idx，
     绝对 tok 值有系统性前移；v3/v4 同一模板同一题，误差同向同量，跨链 tok 差可比较。
2) 跨链配对按 (qid, value) 重算（dict 覆盖口径，对齐 794：同键后值覆盖先值），
   把未双同配对分两档：
   A 档：line 同、tok 偏（行内 BPE 位置层候选）
   B 档：line 也不同（行拆并层候选）
   只量化位置差分布与值形态，不下「真分叉 / 切刀」归因（v3 正文未回存，做不了行文本对照）。

输入：
  p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）
输出：
  p795_tok_caliber_audit.json
"""
import json, os, statistics
from collections import Counter

RG = os.path.dirname(os.path.abspath(__file__))
BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"


def load(fn):
    rows = []
    with open(os.path.join(BASE, fn), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def vp_index(rows):
    """dict 覆盖口径（同键后值覆盖先值），对齐 794；另记同键重复次数。"""
    idx, dup = {}, Counter()
    for r in rows:
        for vp in r["vp"]:
            key = (r["qid"], repr(vp["value"]))
            if key in idx:
                dup[key] += 1
            idx[key] = vp
    return idx, dup


def num_kind(v):
    return "int" if abs(v - round(v)) < 1e-9 else "frac"


v3, v3_dup = vp_index(load("p761_value_points.jsonl"))
v4, v4_dup = vp_index(load("p762_value_points.jsonl"))

both_same, A, B = [], [], []
keys = sorted(set(v3) & set(v4))
for key in keys:
    x, y = v3[key], v4[key]
    line_same = x["line"] == y["line"]
    tok_same = x["tok"] == y["tok"]
    rec = {
        "qid": key[0],
        "value": x["value"],
        "kind": num_kind(x["value"]),
        "v3": {"line": x["line"], "tok": x["tok"]},
        "v4": {"line": y["line"], "tok": y["tok"]},
    }
    if line_same and tok_same:
        both_same.append(rec)
    elif line_same and not tok_same:
        rec["tok_diff"] = y["tok"] - x["tok"]
        rec["tok_abs"] = abs(rec["tok_diff"])
        rec["line_diff"] = 0
        A.append(rec)
    else:
        rec["line_diff"] = y["line"] - x["line"]
        rec["line_abs"] = abs(rec["line_diff"])
        rec["tok_diff"] = y["tok"] - x["tok"]
        rec["tok_abs"] = abs(rec["tok_diff"])
        B.append(rec)

A_abs = [r["tok_abs"] for r in A]
A_dir = Counter("v4>v3" if r["tok_diff"] > 0 else "v4<v3" for r in A)
A_bucket = Counter("<=3" if d <= 3 else ("4-10" if d <= 10 else ">10") for d in A_abs)
B_line_abs = [r["line_abs"] for r in B]

out = {
    "round": 795,
    "method": "tok口径回读 + 跨链位置差两档静态分布；dict覆盖口径对齐794；v3正文未回存，不做行文本对照",
    "caliber": {
        "line": "text 按换行切，1-indexed 行号",
        "tok": "全局 BPE 下标（full=prompt+text 的 token 序列），非行内位置",
        "offset_note": "char_idx=off(相对text)+idx(行内)，未补偿 prompt 前缀字符长度；绝对 tok 系统性前移；v3/v4 同向同量，跨链 tok 差可比较",
        "source_script": "p761_collect_v3.py L113-133 / p762_collect_v4.py L119-138",
    },
    "pairing": {
        "key": "(qid, value repr)，dict 覆盖",
        "common_paired": len(both_same) + len(A) + len(B),
        "both_same": len(both_same),
        "A_line_same_tok_shift": len(A),
        "B_line_diff": len(B),
        "v3_dup_key": {f"q{k[0]}={k[1]}": v for k, v in v3_dup.items()},
        "v4_dup_key": {f"q{k[0]}={k[1]}": v for k, v in v4_dup.items()},
    },
    "A_tok_shift": {
        "n": len(A),
        "abs_median": statistics.median(A_abs) if A_abs else None,
        "abs_min": min(A_abs) if A_abs else None,
        "abs_max": max(A_abs) if A_abs else None,
        "bucket": dict(A_bucket),
        "direction": dict(A_dir),
        "value_kind": dict(Counter(r["kind"] for r in A)),
        "detail": A,
    },
    "B_line_diff": {
        "n": len(B),
        "line_abs_median": statistics.median(B_line_abs) if B_line_abs else None,
        "line_abs_max": max(B_line_abs) if B_line_abs else None,
        "detail": B,
    },
    "boundaries": [
        "tok 为全局下标，prompt 前缀未补偿；绝对 tok 值不可直接当行内位置读",
        "v3 正文未回存，A 档无法对照行文本，tok 偏是 BPE 切刀还是归属漂移挂起",
        "20 题小样本；本轮只分布量化，不归因为推理分叉",
        "raw logits 未落盘，ent/dl 与 token 级别复核需扩池重采集",
    ],
}

with open(os.path.join(RG, "p795_tok_caliber_audit.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

print("paired", out["pairing"]["common_paired"],
      "both", len(both_same), "A(line同tok偏)", len(A), "B(line不同)", len(B))
if A_abs:
    print("A tok_abs median", statistics.median(A_abs),
          "min", min(A_abs), "max", max(A_abs),
          "bucket", dict(A_bucket), "dir", dict(A_dir))
if B_line_abs:
    print("B line_abs median", statistics.median(B_line_abs), "max", max(B_line_abs))
print("dup keys v3", dict(v3_dup), "v4", dict(v4_dup))
