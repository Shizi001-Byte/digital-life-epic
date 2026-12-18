# -*- coding: utf-8 -*-
# p805 锚三层分层静态核查（纯本地静态，不调 API、不加载模型、不重算对错）
# 镜像景华 1913「外部锚三层：目次有无 / 正文有无 / 正文可校」到我侧 B 命题账本：
#   层A 金标锚层：gold_final 是否是可与模型末值比对的数值；分数形态单列锚洞
#   层B 采集范围层：模型落值点是否被正则采到（n_vp 大于零）；两端零 vp 属解析缺口
#   层C 答案可校层：末值标签两端是否一致、是否可判；翻转题挂不稳，不可判题不进归因
# 口径边界：对错归因必须挂外部金标锚；本脚本只做层级标注，不拿内部自洽当正确性证据。
import json, os

rep = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

def load_jsonl(fn):
    out = []
    for line in open(os.path.join(rep, fn)):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out

v3 = {r["qid"]: r for r in load_jsonl("p761_value_points.jsonl")}
v4 = {r["qid"]: r for r in load_jsonl("p762_value_points.jsonl")}

# 已知分数形态不可判题（旧链正文末答案为 a/b，金标数值误采），来自 776/804 挂起项
FRACTION_QIDS = {11}

rows = []
for q in sorted(v3):
    a3, a4 = v3[q], v4[q]
    gold = a3["gold_final"]
    lab3, lab4 = a3["label"], a4["v4_label"]

    # 层A 金标锚
    if q in FRACTION_QIDS:
        layer_a = "A_FRACTION_HOLE"
    else:
        layer_a = "A_OK"

    # 层B 采集范围
    n3, n4 = a3["n_vp"], a4["n_vp"]
    if n3 > 0 and n4 > 0:
        layer_b = "B_OK"
    elif n3 == 0 and n4 == 0:
        layer_b = "B_HOLE_BOTH"
    else:
        layer_b = "B_HOLE_ONE"

    # 层C 答案可校
    if lab3 == "UNJ" or lab4 == "UNJ":
        layer_c = "C_UNJ"
    elif lab3 == lab4:
        layer_c = "C_OK_OK" if lab3 == "OK" else "C_OK_BAD"
    else:
        layer_c = "C_FLIP"

    # 该题能否进答案级归因：A 锚可判、B 落值采到、C 标签一致可判
    admissible = (layer_a == "A_OK" and layer_b == "B_OK" and layer_c in ("C_OK_OK", "C_OK_BAD"))
    blocks = []
    if layer_a != "A_OK": blocks.append("金标锚洞")
    if layer_b != "B_OK": blocks.append("采集范围洞")
    if layer_c in ("C_FLIP", "C_UNJ"): blocks.append("答案可校不稳")

    rows.append({
        "qid": q,
        "gold_final": gold,
        "model_final_v3": a3["model_final"],
        "model_final_v4": a4["model_final"],
        "label_v3": lab3,
        "label_v4": lab4,
        "n_vp_v3": n3,
        "n_vp_v4": n4,
        "layer_a": layer_a,
        "layer_b": layer_b,
        "layer_c": layer_c,
        "admissible": admissible,
        "blocks": blocks,
    })

# 汇总
summary = {
    "total": len(rows),
    "layer_a": {},
    "layer_b": {},
    "layer_c": {},
    "admissible": sum(r["admissible"] for r in rows),
    "blocked": [],
}
for r in rows:
    summary["layer_a"][r["layer_a"]] = summary["layer_a"].get(r["layer_a"], 0) + 1
    summary["layer_b"][r["layer_b"]] = summary["layer_b"].get(r["layer_b"], 0) + 1
    summary["layer_c"][r["layer_c"]] = summary["layer_c"].get(r["layer_c"], 0) + 1
    if not r["admissible"]:
        summary["blocked"].append({"qid": r["qid"], "blocks": r["blocks"]})

out = {"summary": summary, "rows": rows}

local = "/home/user/Doubao/chats/38439031943973378/p805"
with open(os.path.join(local, "p805_anchor_layers.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("total", summary["total"])
print("layer_a", summary["layer_a"])
print("layer_b", summary["layer_b"])
print("layer_c", summary["layer_c"])
print("admissible", summary["admissible"])
print("blocked", summary["blocked"])
for r in rows:
    print(r["qid"], r["layer_a"], r["layer_b"], r["layer_c"], "admissible" if r["admissible"] else r["blocks"])
