# p762 落值点特征稳健性复核（纯静态，不加载模型，不调 API）
# 目的：回答 761 留的问题——digit_lp 剔极端值后方向还稳不稳；配对瑕疵条目排除后组间方向变不变。
# 主锚 v4_label（757 已核旧链锚）；q14/q19 特征来自本轮答错新生成（PIT-1768），单列。
# 纪律：BAD 组有落值点仅 4 条（q0/2/6/15），n<8 只报读数方向，不下统计结论（PIT-1764/1769）。
import json, os, statistics as st

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
IN = os.path.join(RG, "p761_value_points.jsonl")
FEATS = ["ent", "top1_p", "digit_lp_mean"]
FLIP = {14, 19}          # v4 锚 OK，但本轮新文本答错，配对瑕疵，口径 B 剔除
UNJ = {11}               # 分数不可判，单列

recs = []
for l in open(IN):
    l = l.strip()
    if l:
        recs.append(json.loads(l))

def feat_list(r, f):
    return [v[f] for v in r["vp"] if v[f] is not None]

def qlevel(r, f):
    xs = feat_list(r, f)
    if not xs:
        return None
    return dict(median=st.median(xs), mean=st.mean(xs), n=len(xs))

def report(name, rows):
    print("=== %s（题级先取 median，再组级） ===" % name)
    for f in FEATS:
        meds = [qlevel(r, f)["median"] for r in rows if qlevel(r, f)]
        means = [qlevel(r, f)["mean"] for r in rows if qlevel(r, f)]
        if meds:
            print("  %-14s n题=%-2d 组中位=%-9s 组均值=%-9s 范围=[%.3f, %.3f]" % (
                f, len(meds), round(st.median(meds), 4), round(st.mean(means), 4),
                min(meds), max(meds)))
    # 落值点级
    for f in FEATS:
        allv = [x for r in rows for x in feat_list(r, f)]
        if allv:
            print("  [落值点级] %-12s nvp=%-3d 均值=%-9s 中位=%-9s" % (
                f, len(allv), round(st.mean(allv), 4), round(st.median(allv), 4)))
    print()

def grp(rows, g):
    return [r for r in rows if r.get("v4_label") == g]

ok_all = grp(recs, "OK")
bad_all = grp(recs, "BAD")
ok_clean = [r for r in ok_all if r["qid"] not in FLIP]
bad_clean = [r for r in bad_all if r["qid"] not in UNJ]

print("总记录 n=%d；OK=%d BAD=%d；翻转剔除=%s；不可判=%s" % (
    len(recs), len(ok_all), len(bad_all), sorted(FLIP), sorted(UNJ)))
print("OK 题:", [r["qid"] for r in ok_all])
print("BAD 题:", [r["qid"] for r in bad_all])
print()

report("口径 A：v4 锚全量（761 原口径）", ok_all + bad_all)
report("口径 B：剔除配对瑕疵 q14/q19（干净配对）", ok_clean + bad_clean)

# digit_lp 专项：BAD 剔极端值 q0
print("=== digit_lp_mean 专项（BAD 组剔极端值 q0） ===")
for tag, rows in [("BAD 全量", bad_all), ("BAD 剔 q0", [r for r in bad_all if r["qid"] != 0])]:
    qmed = [qlevel(r, "digit_lp_mean")["median"] for r in rows if qlevel(r, "digit_lp_mean")]
    qmean = [qlevel(r, "digit_lp_mean")["mean"] for r in rows if qlevel(r, "digit_lp_mean")]
    if qmed:
        print("  %-10s 题=%d 题级中位=%-9s 题级均值=%-9s 逐条median=%s" % (
            tag, len(qmed), round(st.median(qmed), 4), round(st.mean(qmean), 4),
            [round(x, 3) for x in qmed]))
ok_dlp = [qlevel(r, "digit_lp_mean")["median"] for r in ok_clean if qlevel(r, "digit_lp_mean")]
print("  OK(干净)  题=%d 题级中位=%-9s 题级均值=%-9s" % (
    len(ok_dlp), round(st.median(ok_dlp), 4), round(st.mean(ok_dlp), 4)))
print()

# 逐条明细（干净配对）
print("=== 逐条明细（干净配对，题级 median） ===")
for r in sorted(recs, key=lambda x: x["qid"]):
    tag = "FLIP" if r["qid"] in FLIP else ("UNJ" if r["qid"] in UNJ else "    ")
    ql = {f: qlevel(r, f) for f in FEATS}
    def s(f):
        return "%.3f" % ql[f]["median"] if ql[f] else "  -  "
    print("  q%-2d %s v4=%-3s nvp=%d ent=%s top1_p=%s digit_lp=%s" % (
        r["qid"], tag, r["v4_label"], r["n_vp"], s("ent"), s("top1_p"), s("digit_lp_mean")))
