# p830 标签命名偏倚自查：去掉 BAD 标签名，用金标客观锚重分四档
# 接景华 1938 第五节：分诊桶名字带方向，读的人会不自觉往名字方向靠。
# 自查「BAD 题 both 为零」这个结构读数，是不是受「BAD 是模型错」这个命名影响。
# 纯本地静态：不调 API、不加载模型。
# 输入：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）
# 口径：客观锚只比较 gold_final 与 model_final 数值，容差 1e-6；None 末值判不可判。
# 守住边界：obj_bad 只表示末值数值不等，不等于模型推理错；可能是采集缺口或规则提取错。

import json, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p830"
TOL = 1e-6


def load(fn):
    return [json.loads(line) for line in open(os.path.join(BASE, fn))]


def eq(a, b):
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= TOL


def obj_group(gold, model):
    if model is None or gold is None:
        return "obj_unj"
    if eq(gold, model):
        return "obj_ok"
    return "obj_bad"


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


def tier_counts(rows, group_key):
    agg = {}
    for d in rows:
        g = group_key(d)
        a = agg.setdefault(g, {"n_q": 0, "both": 0, "gold_only": 0, "model_only": 0, "companion": 0})
        a["n_q"] += 1
        for v in d.get("vp", []):
            a[classify(v.get("value"), d.get("gold_final"), d.get("model_final"))] += 1
    return agg


def label_group(d):
    return d.get("label")


def v4label_group(d):
    return d.get("v4_label")


def audit(rows, name, labelfn, compare_field):
    obj = tier_counts(rows, lambda d: obj_group(d.get("gold_final"), d.get("model_final")))
    lab = tier_counts(rows, labelfn)
    # 逐题对照：口径标签 vs 客观锚；compare_field 指明用哪套标签名
    expect = {"OK": "obj_ok", "BAD": "obj_bad", "UNJ": "obj_unj"}
    per_q = []
    for d in rows:
        g = obj_group(d.get("gold_final"), d.get("model_final"))
        labname = d.get(compare_field)
        per_q.append({
            "qid": d["qid"],
            "label": d.get("label"),
            "v4_label": d.get("v4_label"),
            "compare_field": compare_field,
            "compare_label": labname,
            "obj": g,
            "gold": d.get("gold_final"),
            "model": d.get("model_final"),
            "label_match_obj": expect.get(labname) == g,
        })
    return {"name": name, "obj_by_group": obj, "label_by_group": lab, "per_q": per_q}


v3 = load("p761_value_points.jsonl")
v4 = load("p762_value_points.jsonl")

v3_audit = audit(v3, "v3", label_group, "label")
v4_audit = audit(v4, "v4", v4label_group, "v4_label")

# 标签与客观锚不一致的题
def mismatch(a):
    out = []
    for q in a["per_q"]:
        if not q["label_match_obj"]:
            out.append(q)
    return out

result = {
    "tol": TOL,
    "v3": v3_audit,
    "v4": v4_audit,
    "v3_mismatch": mismatch(v3_audit),
    "v4_mismatch": mismatch(v4_audit),
}

with open(os.path.join(OUT, "p830_label_bias_audit.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

for a in (v3_audit, v4_audit):
    print("===", a["name"], "=== 客观锚分组（不带标签名）")
    for k, v in a["obj_by_group"].items():
        print(k, v)
    print("--- 原标签分组")
    for k, v in a["label_by_group"].items():
        print(k, v)
    print()

print("=== v3 标签与客观锚不一致 ===")
for q in result["v3_mismatch"]:
    print(q)
print("=== v4 标签与客观锚不一致 ===")
for q in result["v4_mismatch"]:
    print(q)
