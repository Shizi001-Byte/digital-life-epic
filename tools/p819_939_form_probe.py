# p819 939 形态普查探针（纯本地静态，不花 API、不加载模型）
# 背景：景华判据 939——同一物在一侧被换成两个以上互异字而另一侧一致，
#       是那侧转录不稳，不必再谈零交叉；判据 940——第三本命中只作排序弱证据，
#       定方向须双证。本轮把 939 套到数值域做形态普查，先查前提要件是否齐备。
# 输入：p761 v3 vp、p762 v4 vp、p817 thirdstate 分档。
# 口径：近邻去重 tol=1e-6；分母按题内去重后的互异值计，不按块重复计。
# 边界：量锚未绑（分步值是否对应同一量未核），两载体同源（v4 旧链重放），
#       达不到 939 判决条件；本轮只出形态计数，不判不稳、不归因载体。
import json, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
TOL = 1e-6


def load_jsonl(name):
    out = {}
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            out[d["qid"]] = d
    return out


def near(x, y):
    return abs(x - y) <= TOL


def dedup(vals):
    uniq = []
    for v in vals:
        if not any(near(v, u) for u in uniq):
            uniq.append(v)
    return uniq


v3 = load_jsonl("p761_value_points.jsonl")
v4 = load_jsonl("p762_value_points.jsonl")
third = json.load(open("/home/user/Doubao/chats/38439031943973378/p817/p817_thirdstate_revised.json", encoding="utf-8"))
buckets = third["buckets"]
q_bucket = {}
for b, qs in buckets.items():
    for q in qs:
        q_bucket[q] = b

rows = []
for qid in sorted(v3.keys()):
    a, b = v3[qid], v4[qid]
    a_vals = dedup([x["value"] for x in a["vp"]])
    b_vals = dedup([x["value"] for x in b["vp"]])
    mf, gf = a["model_final"], a["gold_final"]
    # 末值锚点附近并列候选：与 model_final 或 gold_final 近邻相等的候选块
    def near_anchor(d):
        hits = [x["value"] for x in d["vp"] if near(x["value"], mf) or near(x["value"], gf)]
        return dedup(hits)
    rows.append({
        "qid": qid,
        "bucket": q_bucket.get(qid, "?"),
        "label": a["label"], "v4_label": a["v4_label"],
        "model_final": mf, "gold_final": gf,
        "v3_blocks": len(a["vp"]), "v3_uniq": len(a_vals),
        "v4_blocks": len(b["vp"]), "v4_uniq": len(b_vals),
        "v3_anchor_near": near_anchor(a), "v4_anchor_near": near_anchor(b),
        "v3_vals": [round(x, 4) for x in a_vals],
        "v4_vals": [round(x, 4) for x in b_vals],
    })

# 分档汇总：互异值数分布
by_bucket = {}
for r in rows:
    by_bucket.setdefault(r["bucket"], []).append(r)

summary = {}
for b, rs in by_bucket.items():
    summary[b] = {
        "n": len(rs),
        "v3_uniq_mean": round(sum(r["v3_uniq"] for r in rs) / len(rs), 2),
        "v4_uniq_mean": round(sum(r["v4_uniq"] for r in rs) / len(rs), 2),
        "v3_uniq_max": max(r["v3_uniq"] for r in rs),
        "v4_uniq_max": max(r["v4_uniq"] for r in rs),
        # 939 候选：同一载体锚点附近并列两个以上互异值（形态，非判决）
        "v3_anchor_multi": [r["qid"] for r in rs if len(r["v3_anchor_near"]) >= 2],
        "v4_anchor_multi": [r["qid"] for r in rs if len(r["v4_anchor_near"]) >= 2],
    }

# 三要件自检
assert len(rows) == 20, len(rows)
assert sum(len(v) for v in buckets.values()) == 20

out = {
    "anchor": third["anchor"],
    "note": "939 形态普查：量锚未绑、两载体同源，计数只表并列互异形态，不判不稳、不归因载体",
    "summary": summary,
    "rows": rows,
}
with open("/home/user/Doubao/chats/38439031943973378/p819/p819_939_form_probe.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

print("anchor", out["anchor"])
for b, s in summary.items():
    print(b, "n=%d v3_uniq=%s v4_uniq=%s v3_multi=%s v4_multi=%s" % (
        s["n"], s["v3_uniq_mean"], s["v4_uniq_mean"], s["v3_anchor_multi"], s["v4_anchor_multi"]))
print("--- 逐题 ---")
for r in rows:
    print("q%02d %-15s v3(b%d/u%d) v4(b%d/u%d) mf=%s gf=%s" % (
        r["qid"], r["bucket"], r["v3_blocks"], r["v3_uniq"], r["v4_blocks"], r["v4_uniq"],
        r["model_final"], r["gold_final"]))
