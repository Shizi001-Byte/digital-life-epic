# p763 v4 旧链重放落值点特征分组对比（静态，不加载模型）
# 主锚：v4_label（757 已核 15/20 旧链锚）；本轮自算 label 仅记录，统计翻转
# v4 特点：特征与标签来自同一条旧链文本，修 PIT-1768 配对错位（对比 p761 是新文本+旧标签）
# 特征：ent / top1_p / digit_lp_mean；落值点级先聚合到题（median/mean/max），再组级统计
# 纪律：小样本 n<8 只报读数方向，不下统计结论（PIT-1764）
import json, os, statistics as st

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
IN = os.path.join(RG, "p762_value_points.jsonl")
FEATS = ["ent", "top1_p", "digit_lp_mean"]

recs = []
for l in open(IN):
    l = l.strip()
    if l:
        recs.append(json.loads(l))

def agg(vps):
    out = {}
    for f in FEATS:
        xs = [v[f] for v in vps if v[f] is not None]
        if xs:
            out[f] = dict(median=round(st.median(xs), 4),
                          mean=round(st.mean(xs), 4),
                          max=round(max(xs), 4), n=len(xs))
        else:
            out[f] = None
    return out

groups = {"OK": [], "BAD": []}
flip = []
for r in recs:
    g = r.get("v4_label", "??")
    if g not in groups:
        continue
    groups[g].append(dict(qid=r["qid"], n_vp=r["n_vp"],
                          round_label=r["label"], agg=agg(r["vp"])))
    if r["label"] != g:
        flip.append((r["qid"], g, r["label"]))

print("=== 总览 ===")
print("落值点记录 n=%d  OK=%d  BAD=%d" % (len(recs), len(groups["OK"]), len(groups["BAD"])))
print("本轮 label 与 v4_label 翻转:", flip if flip else "无")
print()

for g in ["OK", "BAD"]:
    rows = groups[g]
    print("=== 组 %s（n=%d） ===" % (g, len(rows)))
    for f in FEATS:
        meds = [x["agg"][f]["median"] for x in rows if x["agg"][f]]
        means = [x["agg"][f]["mean"] for x in rows if x["agg"][f]]
        maxs = [x["agg"][f]["max"] for x in rows if x["agg"][f]]
        if meds:
            print("  %-14s 组中位median=%-9s 组均值mean=%-9s 最大max=%-9s 落值点n=%d" % (
                f, round(st.median(meds), 4), round(st.mean(means), 4),
                round(st.mean(maxs), 4), sum(x["agg"][f]["n"] for x in rows if x["agg"][f])))
    for x in rows:
        line = "  q%d vp=%d" % (x["qid"], x["n_vp"])
        for f in FEATS:
            if x["agg"][f]:
                line += " | %s med=%s" % (f, x["agg"][f]["median"])
        print(line)
    print()

if len(groups["OK"]) >= 1 and len(groups["BAD"]) >= 1:
    print("=== 组间方向（BAD 减 OK，题级均值） ===")
    def grp_mean(g, f):
        xs = []
        for x in groups[g]:
            if x["agg"][f]:
                xs.append(x["agg"][f]["mean"])
        return st.mean(xs) if xs else None
    for f in FEATS:
        ok, bad = grp_mean("OK", f), grp_mean("BAD", f)
        if ok is not None and bad is not None:
            d = round(bad - ok, 4)
            print("  %-14s OK=%s BAD=%s Δ(BAD-OK)=%s" % (f, round(ok, 4), round(bad, 4), d))
    if len(recs) < 8:
        print("  [小样本 n=%d，仅读数方向，不下统计结论]" % len(recs))
