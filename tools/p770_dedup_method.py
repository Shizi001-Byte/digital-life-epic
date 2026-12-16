#!/usr/bin/env python3
# p770: v4 落值点按 766 规则 (line,tok) 去重留一，重算 method 分层；补剔 q0 极端值稳健口径
# 纯静态，不加载模型，不调 API
# 输入: p762_value_points.jsonl (v4 干净配对)
# 输出: p770_dedup_method.jsonl, 打印未去重/去重/剔极端值三口径对照
import json, statistics, os
from collections import Counter

BASE = os.path.dirname(os.path.abspath(__file__))
VDIR = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

rows = [json.loads(l) for l in open(os.path.join(VDIR, "p762_value_points.jsonl")) if l.strip()]

KEYS = ["ent", "top1_p", "digit_lp_mean"]

def dedup_vps(vps):
    """766 去重: 同 (line,tok) 留一，保留首条。"""
    seen, out = set(), []
    for v in vps:
        k = (v["line"], v["tok"])
        if k in seen:
            continue
        seen.add(k)
        out.append(v)
    return out

def med(vals):
    vals = [v for v in vals if v is not None]
    return statistics.median(vals) if vals else None

def mean(vals):
    vals = [v for v in vals if v is not None]
    return statistics.mean(vals) if vals else None

def per_row(vps):
    return {k: med([v[k] for v in vps]) for k in KEYS}

def group_table(rows, dedup, drop_q0=False):
    groups = {}
    for r in rows:
        vps = r["vp"]
        if dedup:
            vps = dedup_vps(vps)
        if not vps:
            continue
        label = r["label"]
        m = r["model_final_method"].split(":")[0]
        if drop_q0 and r["qid"] == 0:
            continue
        pr = per_row(vps)
        groups.setdefault((label, m), []).append({"qid": r["qid"], **pr})
    return groups

def fmt(v):
    return f"{v:.4f}" if v is not None else "  -  "

def print_table(title, groups):
    print(f"\n=== {title} ===")
    for (label, m), items in sorted(groups.items()):
        n = len(items)
        row = {}
        for k in KEYS:
            row[k] = (med([x[k] for x in items]), mean([x[k] for x in items]))
        qids = [x["qid"] for x in items]
        print(f"{label:4s} {m:10s} n={n}")
        for k in KEYS:
            md, mn = row[k]
            print(f"      {k:15s} median={fmt(md)}  mean={fmt(mn)}")
        print(f"      q={qids}")

# 1. 未去重基线（769 口径复算）
g_raw = group_table(rows, dedup=False)
print_table("未去重基线（复算 769 口径）", g_raw)

# 2. 766 去重后
g_dedup = group_table(rows, dedup=True)
print_table("766 去重留一后", g_dedup)

# 3. 去重 + 剔 q0 极端值（digit_lp 稳健口径，PIT-1771）
g_drop = group_table(rows, dedup=True, drop_q0=True)
print_table("去重 + 剔 q0 极端值", g_drop)

# 4. 逐条去重前后点数对照
print("\n=== 逐条去重点数对照 ===")
detail = []
for r in rows:
    vps = r["vp"]
    dd = dedup_vps(vps)
    changed = len(vps) != len(dd)
    detail.append({"qid": r["qid"], "label": r["label"], "method": r["model_final_method"],
                   "n_raw": len(vps), "n_dedup": len(dd), "changed": changed})
    if changed:
        print(f"q{r['qid']:2d} {r['label']:4s} {r['model_final_method']:22s} raw={len(vps)} dedup={len(dd)}")

with open(os.path.join(BASE, "p770_dedup_method.jsonl"), "w") as f:
    for d in detail:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")

# 5. 去重前后组级中位差（看信号方向是否被重复点拉动）
print("\n=== 去重前后组级中位差（dedup - raw）===")
for key in KEYS:
    print(f"-- {key} --")
    for k in sorted(g_raw.keys()):
        if k not in g_dedup:
            continue
        a = med([x[key] for x in g_raw[k]])
        b = med([x[key] for x in g_dedup[k]])
        if a is None or b is None:
            continue
        print(f"   {k[0]:4s} {k[1]:10s} {fmt(a)} -> {fmt(b)}  Δ={b-a:+.4f}")
