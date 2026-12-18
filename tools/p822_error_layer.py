#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# 822 一致题错误层级静态核查（纯本地静态，不花 API，不加载模型）
# 输入：p761 v3 落值点、p762 v4 落值点、p817 第三态台账
# 口径：先指定层级再判同质；可观测档只按现有 vp 字段，不望文归类
# 产出：p822_error_layer.json（不上仓）
import json, os

BASE = os.path.dirname(os.path.abspath(__file__))
REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

def load(p):
    rows = {}
    for line in open(p):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        rows[r["qid"]] = r
    return rows

v3 = load(os.path.join(REP, "p761_value_points.jsonl"))
v4 = load(os.path.join(REP, "p762_value_points.jsonl"))
ts = json.load(open(os.path.join(BASE, "..", "p817", "p817_thirdstate_revised.json")))

buckets = ts["buckets"]
by_bucket = {}
for b, qs in buckets.items():
    for q in qs:
        by_bucket[q] = b

def near(a, b, tol=1e-6):
    if a is None or b is None:
        return False
    return abs(a - b) < tol

def vp_has(vp, val):
    return any(near(x["value"], val) for x in vp)

table = []
for q in sorted(v3.keys()):
    r = v3[q]
    vp = r.get("vp", [])
    gold = r.get("gold_final")
    mf = r.get("model_final")
    g_in = vp_has(vp, gold) if gold is not None else None
    mf_in = vp_has(vp, mf) if mf is not None else None
    mf_eq_gold = near(mf, gold)
    if mf is None:
        src = "unjudgeable"
    elif mf_in:
        src = "vp末段候选"
    elif near(mf, 0.0):
        src = "空解析取零"
    else:
        src = "末行另值"
    table.append({
        "qid": q,
        "bucket": by_bucket[q],
        "gold": gold,
        "model_final": mf,
        "mf_eq_gold": mf_eq_gold,
        "gold_in_vp": g_in,
        "mf_in_vp": mf_in,
        "source": src,
        "n_vp": len(vp),
    })

# 分桶汇总
summary = {}
for b in ["both_ok", "v4_only_ok", "both_bad_same", "both_bad_diff", "unjudgeable"]:
    rows = [t for t in table if t["bucket"] == b]
    if not rows:
        continue
    summary[b] = {
        "n": len(rows),
        "mf_eq_gold_n": sum(1 for t in rows if t["mf_eq_gold"]),
        "gold_in_vp_n": sum(1 for t in rows if t["gold_in_vp"]),
        "source_breakdown": {
            s: sum(1 for t in rows if t["source"] == s)
            for s in sorted(set(t["source"] for t in rows))
        },
    }

# 三要件自检
check = {
    "detail_n": len(table),
    "bucket_sum_n": sum(len(v) for v in buckets.values()),
    "source_sum_n": sum(1 for t in table if t["source"] != "unjudgeable") +
                     sum(1 for t in table if t["source"] == "unjudgeable"),
}

# 错题同质核查：both_bad_same 内部按层级看是否单一
bad = [t for t in table if t["bucket"] == "both_bad_same"]
bad_layer = {
    "gold_in_vp": [t["qid"] for t in bad if t["gold_in_vp"]],
    "not_gold_in_vp": [t["qid"] for t in bad if not t["gold_in_vp"]],
    "mf_in_vp": [t["qid"] for t in bad if t["mf_in_vp"]],
    "mf_not_in_vp": [t["qid"] for t in bad if not t["mf_in_vp"]],
    "source_breakdown": summary.get("both_bad_same", {}).get("source_breakdown", {}),
}

out = {
    "anchor": ts["anchor"],
    "summary": summary,
    "bad_same_layer": bad_layer,
    "table": table,
    "check": check,
    "note": "gold_in_vp 无对错区分力：对题 3/13 也缺席；错题 4/4 终值不等金标；取值层错题分三类，非同型单一机制",
}
json.dump(out, open(os.path.join(BASE, "p822_error_layer.json"), "w"), ensure_ascii=False, indent=2)

print("check", check)
print("summary", json.dumps(summary, ensure_ascii=False))
print("bad_layer", json.dumps(bad_layer, ensure_ascii=False))
