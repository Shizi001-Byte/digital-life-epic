#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p818 零交叉核查（判据938映射到 v3/v4 两载体）。
景华判据938：版本用字特征须零交叉——两本内部都出现两种写法，占比差再大只是密度差；
只有甲只用A、乙只用B、互不出现才算指纹。占比高不是专属，看交叉率不看占比。
映射本侧：v3 链 / v4 链两载体，某特征值只在一端 vp 值集合出现、另一端零出现 = 零交叉专属；
两端集合都含 = 密度差共现。

粒度边界（必须随读数标注）：
- 当前只有 vp 值集合，v3/v4 均无 text 正文；交叉是数值集合级，不是正文级。
- 同量归属、量锚角色、错法维度，要 v3 正文回存 + 分步值层才能判，当前挂起。
- v4 是旧链重放 replay=True；v3/v4 vp 若同源，集合相同只证可复现，不证载体独立。
"""
import json, os, glob

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT_DIR = "/home/user/Doubao/chats/38439031943973378/p818"

def load(path):
    rows = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows[r["qid"]] = r
    return rows

def near(a, b, tol=1e-6):
    return abs(a - b) <= tol

def vals(r):
    return [vp["value"] for vp in r.get("vp", [])]

def contains(seq, x, tol=1e-6):
    return any(near(v, x, tol) for v in seq)

v3 = load(os.path.join(BASE, "p761_value_points.jsonl"))
v4 = load(os.path.join(BASE, "p762_value_points.jsonl"))
ts = json.load(open(os.path.join(OUT_DIR, "p817_thirdstate_revised.json"))) if os.path.exists(os.path.join(OUT_DIR, "p817_thirdstate_revised.json")) else None

# 817 thirdstate 在 p817 目录
p817_dir = "/home/user/Doubao/chats/38439031943973378/p817"
ts = json.load(open(os.path.join(p817_dir, "p817_thirdstate_revised.json")))
bucket_of = {t["qid"]: t["bucket"] for t in ts["table"]}

assert len(v3) == 20 and len(v4) == 20, (len(v3), len(v4))
assert sorted(v3.keys()) == sorted(v4.keys()), "qid 不对齐"

detail = []
identical = 0
for qid in sorted(v3.keys()):
    a, b = v3[qid], v4[qid]
    va, vb = vals(a), vals(b)
    # 集合（按近邻去重，避免浮点噪声重复）
    def uniq(seq):
        out = []
        for x in seq:
            if not contains(out, x):
                out.append(x)
        return out
    ua, ub = uniq(va), uniq(vb)
    inter = [x for x in ua if contains(ub, x)]
    a_only = [x for x in ua if not contains(ub, x)]
    b_only = [x for x in ub if not contains(ua, x)]
    same = (len(a_only) == 0 and len(b_only) == 0)
    identical += same
    row = {
        "qid": qid,
        "bucket": bucket_of.get(qid),
        "v3_label": a.get("label"),
        "v4_label": a.get("v4_label"),
        "gold_final": a.get("gold_final"),
        "v3_model_final": a.get("model_final"),
        "v4_model_final": b.get("model_final"),
        "v3_n_vp": len(ua),
        "v4_n_vp": len(ub),
        "intersection": inter,
        "v3_only": a_only,
        "v4_only": b_only,
        "sets_identical": same,
    }
    # 错值 / 翻转值交叉核查（判据938落点）
    v3f, v4f = a.get("model_final"), b.get("model_final")
    cross = {}
    if v3f is not None:
        cross["v3_final_in_v4_vp"] = contains(vb, v3f)
    if v4f is not None:
        cross["v4_final_in_v3_vp"] = contains(va, v4f)
    row["final_cross"] = cross
    detail.append(row)

# 分档汇总：每档内 v3_only / v4_only / 两端共现计数
buckets = {}
for r in detail:
    bk = r["bucket"]
    d = buckets.setdefault(bk, {"n": 0, "sets_identical": 0, "v3_only_nonempty": 0, "v4_only_nonempty": 0})
    d["n"] += 1
    d["sets_identical"] += int(r["sets_identical"])
    d["v3_only_nonempty"] += int(len(r["v3_only"]) > 0)
    d["v4_only_nonempty"] += int(len(r["v4_only"]) > 0)

# 错值交叉明细：双误同形 4 题、翻转 2 题
focus = []
for r in detail:
    if r["bucket"] in ("both_bad_same", "v4_only_ok"):
        focus.append({
            "qid": r["qid"], "bucket": r["bucket"],
            "v3_final": r["v3_model_final"], "v4_final": r["v4_model_final"],
            "gold": r["gold_final"],
            "final_cross": r["final_cross"],
            "v3_only": r["v3_only"], "v4_only": r["v4_only"],
        })

report = {
    "anchor": {"pool": 514, "sample": 20, "v3": 20, "v4": 20},
    "caliber": "vp 值集合级交叉；v3/v4 均无 text 正文；量锚归属与错法维度挂起，待 v3 正文回存 + 分步值层。",
    "summary": {
        "identical_sets": identical,
        "diff_sets": 20 - identical,
        "bucket_breakdown": buckets,
    },
    "focus_cross": focus,
    "detail": detail,
}

os.makedirs(OUT_DIR, exist_ok=True)
out = os.path.join(OUT_DIR, "p818_zero_cross.json")
with open(out, "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

# 三要件自检
back = json.load(open(out))
assert len(back["detail"]) == 20, "明细须 20 题"
assert sum(d["n"] for d in buckets.values()) == 20, "分档合计须 20"
print("题数", len(detail), "集合相同", identical, "集合不同", 20 - identical)
print("分档", json.dumps(buckets, ensure_ascii=False))
print("--- focus ---")
for f in focus:
    print(json.dumps(f, ensure_ascii=False))
print("OUT", out)
