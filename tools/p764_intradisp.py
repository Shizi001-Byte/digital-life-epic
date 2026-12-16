# p764 静态复核：题内离散度（不加载模型，不调 API）
# 假设检验：错例的不确定性是不是被题内平均抹掉了——
# 即错例内部是否有的点很不确定、有的点很自信，平均后与 OK 持平。
# 现有 vp 只存单点 ent/top1_p/digit_lp_mean，无 top-k 分布/逐 token 序列，故只算题内离散度与位置比例。
# 数据：p762_value_points.jsonl（v4 干净配对）；链长 n_tok 对齐 p514_chains.jsonl。
# 纪律：BAD 仅 4 条有特征，n 极小，只报读数方向，不下统计结论（PIT-1769）。
import json, os, statistics as st

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
VP = os.path.join(RG, "p762_value_points.jsonl")
CH = os.path.join(RG, "p514_chains.jsonl")

ch = {json.loads(l)["qid"]: json.loads(l) for l in open(CH) if l.strip()}
recs = [json.loads(l) for l in open(VP) if l.strip()]

def summarize(vps, n_tok):
    if not vps:
        return None
    ent = [v["ent"] for v in vps]
    t1 = [v["top1_p"] for v in vps]
    dl = [v["digit_lp_mean"] for v in vps if v["digit_lp_mean"] is not None]
    pos = [v["tok"] / n_tok if n_tok else None for v in vps]
    pos = [p for p in pos if p is not None]
    dig = [v["top1_is_digit"] for v in vps]
    out = dict(
        n_vp=len(vps),
        ent_med=round(st.median(ent), 4), ent_max=round(max(ent), 4),
        ent_std=round(st.pstdev(ent), 4) if len(ent) > 1 else 0.0,
        t1_med=round(st.median(t1), 4), t1_min=round(min(t1), 4),
        t1_std=round(st.pstdev(t1), 4) if len(t1) > 1 else 0.0,
        dl_med=round(st.median(dl), 4) if dl else None,
        dl_min=round(min(dl), 4) if dl else None,
        pos_med=round(st.median(pos), 3) if pos else None,
        pos_max=round(max(pos), 3) if pos else None,
        dig_rate=round(sum(1 for d in dig if d) / len(dig), 3),
    )
    return out

rows = []
for r in recs:
    n_tok = ch.get(r["qid"], {}).get("n_tok")
    s = summarize(r["vp"], n_tok)
    rows.append(dict(qid=r["qid"], v4=r.get("v4_label"), label=r["label"],
                     n_tok=n_tok, s=s))

OK = [x for x in rows if x["v4"] == "OK" and x["s"]]
BAD = [x for x in rows if x["v4"] == "BAD" and x["s"]]
UNJ = [x for x in rows if x["label"] == "UNJ"]

print("=== 逐条（仅列有特征） ===")
for x in rows:
    if x["s"]:
        s = x["s"]
        print("q%-2d %s n_vp=%2d ent[med=%.3f max=%.3f std=%.3f] t1[med=%.3f min=%.3f std=%.3f] dl[med=%.3f min=%.3f] pos[med=%.2f max=%.2f] dig=%.2f"
              % (x["qid"], x["v4"], s["n_vp"], s["ent_med"], s["ent_max"], s["ent_std"],
                 s["t1_med"], s["t1_min"], s["t1_std"],
                 s["dl_med"] if s["dl_med"] is not None else 0,
                 s["dl_min"] if s["dl_min"] is not None else 0,
                 s["pos_med"] if s["pos_med"] is not None else 0,
                 s["pos_max"] if s["pos_max"] is not None else 0, s["dig_rate"]))
    else:
        print("q%-2d %s n_vp=0（无特征，单列）" % (x["qid"], x["v4"]))

def grp(rows, key, sub):
    vals = [x["s"][key] for x in rows if x["s"][key] is not None]
    return round(st.mean(vals), 4) if vals else None

print("\n=== 组级均值（OK n=%d / BAD n=%d） ===" % (len(OK), len(BAD)))
keys = ["ent_med", "ent_max", "ent_std", "t1_med", "t1_min", "t1_std",
        "dl_med", "dl_min", "pos_med", "pos_max", "dig_rate"]
for k in keys:
    ok, bad = grp(OK, k, None), grp(BAD, k, None)
    if ok is not None and bad is not None:
        print("  %-10s OK=%-9s BAD=%-9s Δ(BAD-OK)=%s" % (k, ok, bad, round(bad - ok, 4)))

print("\n注：BAD 仅 %d 条有特征；q11 UNJ 不可判单列；q8 vp=0 无特征。" % len(BAD))
print("注：本脚本只做题内离散度与位置比例，未重算 top-k 熵/连续 logprob 轨迹（原始序列未存）。")
