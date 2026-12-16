#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p766 去重口径复核：按 (tok,line) 同位置去重，重算链级/组级读数，
对比去重前后方向是否变。特征同位置四条完全相同（ent/t1/dl 一致），留第一条。
"""
import json, os, statistics, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
v4 = [json.loads(l) for l in open(os.path.join(BASE, "p762_value_points.jsonl")) if l.strip()]

def chain_stats(vp):
    if not vp:
        return None
    ent = [x["ent"] for x in vp]; t1 = [x["top1_p"] for x in vp]; dl = [x["digit_lp_mean"] for x in vp]
    return {
        "ent_med": statistics.median(ent), "ent_max": max(ent), "ent_min": min(ent),
        "t1_med": statistics.median(t1), "t1_min": min(t1),
        "dl_med": statistics.median(dl), "dl_min": min(dl),
    }

def dedup(vp):
    seen = set(); out = []
    for x in vp:
        k = (x["tok"], x["line"])
        if k in seen:
            continue
        seen.add(k); out.append(x)
    return out

def summarize(rows, label):
    ent_med = [r["ent_med"] for r in rows]; t1_med = [r["t1_med"] for r in rows]
    dl_med = [r["dl_med"] for r in rows]
    print("  %s n=%d  ent_med OK/BAD 组中位: ent=%.4f  t1=%.4f  dl=%.4f" % (
        label, len(rows), statistics.median(ent_med), statistics.median(t1_med), statistics.median(dl_med)))

for mode in ["原始", "去重后"]:
    print("=" * 60); print(mode)
    groups = collections.defaultdict(list)
    vp_count = collections.Counter()
    for d in v4:
        vp = d["vp"]
        if mode == "去重后":
            vp = dedup(vp)
        st = chain_stats(vp)
        lab = d.get("v4_label") or d.get("label")
        if d["n_vp"] > 0 or vp:
            groups[lab].append(st)
            vp_count[lab] += len(vp)
        if d["qid"] == 10:
            print("  q10 n_vp %d->%d  去重后 stats: %s" % (d["n_vp"], len(vp), st))
    for lab in ["OK", "BAD"]:
        summarize(groups[lab], lab)
    print("  点数合计:", dict(vp_count))
