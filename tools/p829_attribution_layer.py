# p829 值归属分层：候选块按值与末值锚的对应关系分档
# 接景华 1937 判据 960：op 落串外记错配，不记数值差；分母不清处数就是自欺
# 对照我方 PIT-1823（候选归属分末值/错值/中间值三档，model_only 不当 gold 证据）、PIT-1827（末段伴随量伪装竞争结果）
# 纯本地静态：不调 API、不加载模型。
# 输入：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）
# 口径坑：top1_is_digit 多为 false（PIT-1766）；None 末值不参与比对；容差 1e-6

import json, os, sys

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p829"
TOL = 1e-6


def load(fn):
    rows = []
    for line in open(os.path.join(BASE, fn)):
        rows.append(json.loads(line))
    return rows


def eq(a, b):
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= TOL


def classify(v, gold, model):
    g = eq(v, gold)
    m = eq(v, model)
    if g and m:
        return "both"
    if g:
        return "gold_only"
    if m:
        return "model_only"
    return "companion"


def layer(rows):
    detail = []
    raw = 0
    by_value = set()
    tier_block = {"both": 0, "gold_only": 0, "model_only": 0, "companion": 0}
    tier_unit = {"both": set(), "gold_only": set(), "model_only": set(), "companion": set()}
    for d in rows:
        qid = d["qid"]
        gold = d.get("gold_final")
        model = d.get("model_final")
        label = d.get("label")
        v4 = d.get("v4_label")
        per = {}
        for v in d.get("vp", []):
            val = v.get("value")
            t = classify(val, gold, model)
            raw += 1
            by_value.add((qid, val))
            tier_block[t] += 1
            tier_unit[t].add((qid, val))
            per.setdefault(val, {"tier": t, "line": v.get("line"), "tok": v.get("tok")})
        detail.append({
            "qid": qid, "label": label, "v4_label": v4,
            "gold_final": gold, "model_final": model,
            "n_vp": d.get("n_vp"), "candidates": per,
        })
    return {
        "raw_blocks": raw,
        "units_by_value": len(by_value),
        "tier_block": tier_block,
        "tier_unit": {k: len(v) for k, v in tier_unit.items()},
        "detail": detail,
    }


def by_label(rows):
    agg = {}
    for d in rows:
        L = d.get("label")
        a = agg.setdefault(L, {"both": 0, "gold_only": 0, "model_only": 0, "companion": 0, "n_q": 0})
        a["n_q"] += 1
        for v in d.get("vp", []):
            t = classify(v.get("value"), d.get("gold_final"), d.get("model_final"))
            a[t] += 1
    return agg


v3_rows = load("p761_value_points.jsonl")
v4_rows = load("p762_value_points.jsonl")
v3 = layer(v3_rows)
v4 = layer(v4_rows)
v3_label = by_label(v3_rows)
v4_label = by_label(v4_rows)

# 跨账同值重复：qid 同值在 v3 与 v4 都出现
v3_set = {(c["qid"], val) for c in v3["detail"] for val in c["candidates"]}
v4_set = {(c["qid"], val) for c in v4["detail"] for val in c["candidates"]}
cross = sorted(v3_set & v4_set)

summary = {
    "tol": TOL,
    "v3": {k: v for k, v in v3.items() if k != "detail"},
    "v4": {k: v for k, v in v4.items() if k != "detail"},
    "v3_by_label": v3_label,
    "v4_by_label": v4_label,
    "cross_repeat": [{"qid": q, "value": val} for q, val in cross],
}

out = {"summary": summary, "v3_detail": v3["detail"], "v4_detail": v4["detail"]}
with open(os.path.join(OUT, "p829_attribution_layer.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("=== v3 ===")
print("raw", v3["raw_blocks"], "by_value", v3["units_by_value"])
print("block", v3["tier_block"])
print("unit", v3["tier_unit"])
print("=== v4 ===")
print("raw", v4["raw_blocks"], "by_value", v4["units_by_value"])
print("block", v4["tier_block"])
print("unit", v4["tier_unit"])
print("=== cross repeat ===", cross)
