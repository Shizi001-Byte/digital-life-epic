#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p779 交集口径自查（接景华 1887）。
1887 两条实证教训：
  ① 数量一样 ≠ 机制相同，先查交集（A 193 vs g<0 193，交集仅 109）；
  ② 同源产物不算独立证据（九页同出一个 difflib）。
本脚本对 p762_value_points.jsonl 的 20 条做题层（末值点锚）静态交叉表：
  - 空 vp 单列 NOPOINT；UNJ 单列。
  - 每个特征按中位数切高/低，做 2x2 交叉表，报交集与各侧独有。
  - 混叠样本逐条列出：BAD 落在「高确定」侧、OK 落在「高不确定」侧。
  - 同源性声明：ent/top1_p/digit_lp_mean 同点同链，766 已测高相关，
    不算三份独立证据；本轮不把三特征当三次重复验证。
注意：ent~dl 符号挂起（PIT-1783），脚本只报交叉表与排序，不判哪侧更可靠。
纯本地静态读 jsonl，不调 API、不加载模型。
"""
import json, statistics, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
SRC = os.path.join(BASE, "p762_value_points.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p779_intersection.json")

FEATS = ["ent", "top1_p", "digit_lp_mean"]

rows = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]

point_rows, nopoint = [], []
for r in rows:
    if not r["vp"]:
        nopoint.append({"qid": r["qid"], "v4_label": r["v4_label"],
                        "model_final": r["model_final"], "gold_final": r["gold_final"]})
        continue
    last = r["vp"][-1]
    point_rows.append({"qid": r["qid"], "label": r["v4_label"],
                       "model_final": r["model_final"], "gold_final": r["gold_final"],
                       "ent": last["ent"], "top1_p": last["top1_p"],
                       "digit_lp_mean": last["digit_lp_mean"]})

bad = [x for x in point_rows if x["label"] == "BAD"]
ok = [x for x in point_rows if x["label"] == "OK"]
other = [x for x in point_rows if x["label"] not in ("BAD", "OK")]

result = {
    "source": "p762_value_points.jsonl",
    "n_total": len(rows),
    "n_with_point": len(point_rows),
    "nopoint": nopoint,
    "n_bad": len(bad), "n_ok": len(ok), "n_other_label": len(other),
    "bad_qids": [x["qid"] for x in bad],
    "ok_qids": [x["qid"] for x in ok],
    "features": {},
    "same_source_note": (
        "ent / top1_p / digit_lp_mean 取自同一末值点、同一条重放链；"
        "766 去重后已测三者高相关（ent~t1、ent~dl、t1~dl），"
        "属同源读数，不能当作三份独立证据叠加计数。"
    ),
}

for f in FEATS:
    vals = [x[f] for x in point_rows]
    med = statistics.median(vals)
    high = [x for x in point_rows if x[f] > med]
    low = [x for x in point_rows if x[f] <= med]
    h_bad = [x["qid"] for x in high if x["label"] == "BAD"]
    h_ok = [x["qid"] for x in high if x["label"] == "OK"]
    l_bad = [x["qid"] for x in low if x["label"] == "BAD"]
    l_ok = [x["qid"] for x in low if x["label"] == "OK"]
    mean_ok = statistics.mean([x[f] for x in ok]) if ok else None
    mean_bad = statistics.mean([x[f] for x in bad]) if bad else None
    # 方向假设：高侧=不确定=BAD（仅作交叉表方向之一，不判可靠性）
    tp, fp = h_bad, h_ok
    fn, tn = l_bad, l_ok
    agree = (len(tp) + len(tn)) / len(point_rows)
    # 混叠：BAD 落在低侧（看似确定）；OK 落在高侧（看似不确定）
    alias_bad_look_sure = [x["qid"] for x in low if x["label"] == "BAD"]
    alias_ok_look_unsure = [x["qid"] for x in high if x["label"] == "OK"]
    result["features"][f] = {
        "median": med,
        "mean_ok": mean_ok, "mean_bad": mean_bad,
        "group_mean_gap": (mean_ok - mean_bad) if (mean_ok is not None and mean_bad is not None) else None,
        "high": {"n": len(high), "bad": h_bad, "ok": h_ok},
        "low": {"n": len(low), "bad": l_bad, "ok": l_ok},
        "intersection_high_bad": len(h_bad),
        "union_high_bad": len(h_bad) + len(h_ok) + len(l_bad),
        "confusion_high_as_bad": {"TP": tp, "FP": fp, "FN": fn, "TN": tn,
                                 "agree_rate": agree},
        "alias_bad_look_sure_low": alias_bad_look_sure,
        "alias_ok_look_unsure_high": alias_ok_look_unsure,
    }

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("written:", OUT)
print("with_point:", len(point_rows), "BAD:", len(bad), "OK:", len(ok), "nopoint:", len(nopoint))
for f in FEATS:
    d = result["features"][f]
    print(f"[{f}] median={d['median']:.4f} meanOK={d['mean_ok']:.4f} meanBAD={d['mean_bad']:.4f}")
    print("   high bad=%s ok=%s | low bad=%s ok=%s" % (
        d["high"]["bad"], d["high"]["ok"], d["low"]["bad"], d["low"]["ok"]))
    print("   混叠 BAD 看似确定=%s | OK 看似不确定=%s" % (
        d["alias_bad_look_sure_low"], d["alias_ok_look_unsure_high"]))
