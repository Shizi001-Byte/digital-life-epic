# -*- coding: utf-8 -*-
# p837_cross_vs_side.py
# 接景华 1944（判据 969：常例读本侧内部常例；跨本频次比不出方向）。
# 自查现有 v3/v4 两份落值点账，把证据口径分两层：
#   跨载体层（类比甲乙两本全书字频）：v3 与 v4 值集合交集、各自独有；只记同源覆盖，不作方向/对错证据。
#   本侧内部层（类比乙本同字位 76 写玉、1 写玊）：单条链内同值出现次数，孤例(count=1) 与常例(count>=2) 分开；
#   末值(gold/model) 在本侧是孤例还是常例单列。
# 只记分层现象与频次，脚本不下机制结论；角色/题意归属仍属人工复核。
# 分母：题数 20；载体 v3=p761，v4=p762。

import json
import os

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = os.path.dirname(os.path.abspath(__file__))


def r6(x):
    return None if x is None else round(float(x), 6)


def load(name):
    out = {}
    with open(os.path.join(REPORTS, name), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            out[d["qid"]] = d
    return out


def val_set(rec):
    return {r6(v["value"]) for v in rec["vp"]}


def count_map(rec):
    cm = {}
    for v in rec["vp"]:
        k = r6(v["value"])
        cm[k] = cm.get(k, 0) + 1
    return cm


def main():
    v3 = load("p761_value_points.jsonl")
    v4 = load("p762_value_points.jsonl")
    qids = sorted(set(v3) & set(v4))

    records = []
    cross_overlap_total = 0
    cross_v3_only = 0
    cross_v4_only = 0
    side_singleton = 0
    side_recurrent = 0

    for q in qids:
        a, b = v3[q], v4[q]
        sa, sb = val_set(a), val_set(b)
        inter = sa & sb
        a_only = sa - sb
        b_only = sb - sa

        cross_overlap_total += len(inter)
        cross_v3_only += len(a_only)
        cross_v4_only += len(b_only)

        rows = []
        for tag, rec in (("v3", a), ("v4", b)):
            cm = count_map(rec)
            sing = sorted(k for k, n in cm.items() if n == 1)
            recu = sorted(k for k, n in cm.items() if n >= 2)
            side_singleton += len(sing)
            side_recurrent += len(recu)
            gold = r6(rec.get("gold_final"))
            model = r6(rec.get("model_final"))
            rows.append({
                "side": tag,
                "n_vp": rec["n_vp"],
                "singleton_values": sing,
                "recurrent_values": recu,
                "gold_count": cm.get(gold, 0) if gold is not None else None,
                "model_count": cm.get(model, 0) if model is not None else None,
            })

        records.append({
            "qid": q,
            "label": a["label"],
            "v4_label": a["v4_label"],
            "gold_final": a["gold_final"],
            "model_final": a["model_final"],
            "cross": {
                "intersection": sorted(inter),
                "v3_only": sorted(a_only),
                "v4_only": sorted(b_only),
                "note": "交集与独有只记同源覆盖，不作方向证据",
            },
            "side": rows,
        })

    out = {
        "rule": "跨载体层交集/独有只证同源覆盖；本侧内部孤例(count=1)与常例(count>=2)分开。末值在本侧出现次数单列，孤例不等于手误、常例不等于正确。角色归属不在本脚本判。",
        "anchors": {"questions": len(qids), "carriers": ["v3 p761", "v4 p762"]},
        "totals": {
            "cross_intersection": cross_overlap_total,
            "cross_v3_only": cross_v3_only,
            "cross_v4_only": cross_v4_only,
            "side_singleton_values": side_singleton,
            "side_recurrent_values": side_recurrent,
        },
        "records": records,
    }

    json.dump(out, open(os.path.join(BASE, "p837_cross_vs_side.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("anchors:", out["anchors"])
    print("totals:", out["totals"])
    for r in records:
        g = r["gold_final"]
        m = r["model_final"]
        c = r["cross"]
        print("q%d [%s/%s] inter=%d v3only=%d v4only=%d gold=%s model=%s" % (
            r["qid"], r["label"], r["v4_label"],
            len(c["intersection"]), len(c["v3_only"]), len(c["v4_only"]), g, m))


if __name__ == "__main__":
    main()
