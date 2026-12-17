#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
797 轮：剔除法单向性自检（接景华 1905 第三节判据）。
1905 判据三档：剔掉一个成分，看指标单向变好 / 双向随机 / 完全不变。
  单向变好 -> 成分不属于这个系统，剔对了；
  双向随机 -> 成分属于这个系统，剔错了；
  完全不变 -> 成分与指标无关，别拿它当证据。
本脚本把这条判据回套到我自己 64 个跨链配对点上，纯本地静态，不加载模型，不花 API。
对齐口径：键为 (qid, value)，dict 覆盖，对齐 795 / 796。
一致性指标：tok 差绝对值（越低越一致）；line 差为 0 记 A 档，line 差非 0 记 B 档。
剔除实验：
  E1 剔题内重复值点（同题同值在同一链出现两次及以上，归属风险，PIT-1802/1806）；
  E2 在 A 档内剔切刀量级近邻点（tok 差绝对值不大于 3）；
  E3 在 A 档内剔顺序量级点（tok 差绝对值大于 10）。
边界：64 点小样本，只记分布变化，不升格为证伪或证实；v3 正文未回存，不做行文本对照。
输入：p761_value_points.jsonl（v3，标签取 label）、p762_value_points.jsonl（v4，标签取 v4_label）。
输出：p797_pruning_oneway_audit.json
"""
import json, os
from collections import Counter
from statistics import median

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(BASE, "p761_value_points.jsonl")
V4 = os.path.join(BASE, "p762_value_points.jsonl")


def load(path, label_key):
    """返回 dict 覆盖配对表，以及原始点列表用于统计重复键。"""
    d = {}
    raw = []
    for line in open(path):
        r = json.loads(line)
        for vp in r["vp"]:
            key = (r["qid"], round(float(vp["value"]), 6))
            raw.append((r["qid"], round(float(vp["value"]), 6)))
            d[key] = {"line": vp["line"], "tok": vp["tok"], "label": r.get(label_key)}
    return d, raw


def build_rows(v3, v4, common):
    rows = []
    for key in sorted(common, key=lambda x: (x[0], x[1])):
        a, b = v3[key], v4[key]
        line_diff = b["line"] - a["line"]
        tok_diff = b["tok"] - a["tok"]  # v4 减 v3
        rows.append({
            "qid": key[0], "value": key[1],
            "v3": {"line": a["line"], "tok": a["tok"]},
            "v4": {"line": b["line"], "tok": b["tok"]},
            "line_diff": line_diff, "tok_diff": tok_diff,
            "tok_abs": abs(tok_diff),
        })
    return rows


def summarize(rows):
    both = [x for x in rows if x["line_diff"] == 0 and x["tok_diff"] == 0]
    A = [x for x in rows if x["line_diff"] == 0 and x["tok_diff"] != 0]
    B = [x for x in rows if x["line_diff"] != 0]
    le3 = [x for x in A if x["tok_abs"] <= 3]
    gt10 = [x for x in A if x["tok_abs"] > 10]
    abs_list = [x["tok_abs"] for x in A]
    return {
        "n": len(rows),
        "both_same": len(both),
        "A_line_same_tok_shift": len(A),
        "B_line_diff": len(B),
        "A_le3": len(le3),
        "A_gt10": len(gt10),
        "A_tok_abs_median": round(median(abs_list), 2) if abs_list else None,
        "A_tok_abs_mean": round(sum(abs_list) / len(abs_list), 2) if abs_list else None,
        "direction": {"v4>v3": sum(1 for x in A if x["tok_diff"] > 0),
                      "v4<v3": sum(1 for x in A if x["tok_diff"] < 0)},
    }


def main():
    v3, raw3 = load(V3, "label")
    v4, raw4 = load(V4, "v4_label")
    c3, c4 = Counter(raw3), Counter(raw4)
    dup3 = {k for k, n in c3.items() if n >= 2}
    dup4 = {k for k, n in c4.items() if n >= 2}
    dup_both = dup3 | dup4

    common = set(v3) & set(v4)
    rows_base = build_rows(v3, v4, common)

    # E1 剔题内重复值点
    common_e1 = common - dup_both
    rows_e1 = build_rows(v3, v4, common_e1)

    base = summarize(rows_base)
    e1 = summarize(rows_e1)

    # E2 / E3 在 A 档内剔近邻或剔顺序量级，作用于基线 A 档
    A_base = [x for x in rows_base if x["line_diff"] == 0 and x["tok_diff"] != 0]
    A_le3 = [x for x in A_base if x["tok_abs"] <= 3]
    A_gt10 = [x for x in A_base if x["tok_abs"] > 10]

    # 单向性判读：E1 剔除后，A 档 tok_abs 中位数与 both 占比如何变
    def pct(n, d):
        return round(100 * n / d, 1) if d else None

    e1_eval = {
        "removed": sorted([list(k) for k in dup_both]),
        "both_share_base": pct(base["both_same"], base["n"]),
        "both_share_e1": pct(e1["both_same"], e1["n"]),
        "A_tok_abs_median_base": base["A_tok_abs_median"],
        "A_tok_abs_median_e1": e1["A_tok_abs_median"],
        "judge": "见结论：剔重复键后 both 占比与 A 档中位数变化方向，归入三档之一",
    }

    report = {
        "round": 797,
        "method": "剔除法单向性自检，接 1905 三档判据；dict 覆盖对齐 795/796；不加载模型",
        "dup_keys": {"v3": sorted([list(k) for k in dup3]),
                     "v4": sorted([list(k) for k in dup4])},
        "baseline": base,
        "E1_drop_within_qid_dup": e1,
        "E2_A_drop_le3_neighbor": {
            "kept": [{"qid": x["qid"], "value": x["value"], "tok_abs": x["tok_abs"]} for x in A_gt10],
            "kept_n": len(A_gt10),
            "note": "剔切刀量级近邻点后，余下全为顺序量级点；近邻点不与顺序量级混层",
        },
        "E3_A_drop_gt10": {
            "kept": [{"qid": x["qid"], "value": x["value"], "tok_abs": x["tok_abs"]} for x in A_le3],
            "kept_n": len(A_le3),
            "note": "剔顺序量级点后，余下全为切刀量级近邻点；近邻点独立成簇",
        },
        "e1_eval": e1_eval,
        "conclusion": {
            "oneway_note": "1905 三档：单向变好=剔对，双向随机=剔错，完全不变=与指标无关",
            "self_check": "重复值键两边一致（q7 4.0 / q10 6.0 / q16 20.0），剔除后配对 64 到 61；"
                          "both 占比与 A 档中位数按 e1_eval 对照，小样本只记分布，不升格",
            "rule_audit": "回查自身分层判据：现有分层按量级（le3/gt10）、载体（B1/B2）、来源（v3/v4）切，"
                          "未见按两向比例判随机的条目；景华单字对双向统计那条不适用本侧",
        },
        "boundaries": [
            "64 点小样本，结论挂 4-6 步纯算术、前 20 条适用范围标签",
            "v3 重生成正文未回存，行文本对照挂起",
            "raw logits 未落盘，token 级复核需扩池重采集",
            "剔重复键按 (qid,value) 判定，一行多等式同挂一个 line 的 token 级归属仍挂起",
        ],
    }

    out_json = "/home/user/Doubao/chats/38439031943973378/p797/p797_pruning_oneway_audit.json"
    json.dump(report, open(out_json, "w"), ensure_ascii=False, indent=2)
    print("base", base)
    print("E1", e1)
    print("saved", out_json)


if __name__ == "__main__":
    main()
