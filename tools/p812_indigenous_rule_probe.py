# -*- coding: utf-8 -*-
# 812 轮：规则内生末值识别静态探针
# 承接 808 挂起项：当前 P2 末值候选是事后标签回套；规则内生识别（末行位置、最右等式）
# 能否在不挂金标前提下剔干净中间值，本轮纯本地静态核，不调 API、不加载模型。
#
# 口径分界（防 PIT-1820 反查冒充内生）：
#   内生识别阶段只用位置/句法特征：line 号、候选顺序索引、is_last_line 标记。
#   回套对照阶段才用事后标签 eq_gold / eq_model / final_match / gold_final / model_final。
# 输入：../p808/p808_isolation_probe.json（808 三口径隔离层读数）。
# 输出：p812_indigenous_rule_probe.json（不上仓）。
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "p808", "p808_isolation_probe.json")
OUT = os.path.join(HERE, "p812_indigenous_rule_probe.json")


def tier(cand):
    # 回套分层：eq_gold 为金标末值；eq_model 为模型错值；其余为中间值。
    if cand["eq_gold"]:
        return "gold_hit"
    if cand["eq_model"]:
        return "model_only"
    return "intermediate"


def r1_last_flag(cands):
    # R1：采集脚本标的末行等式（is_last_line 真）。
    return [i for i, c in enumerate(cands) if c["is_last_line"]]


def rightmost(cands):
    # R2：静态最右——line 最大，行内取候选顺序最末（行内从左到右排列）。
    if not cands:
        return None
    best = 0
    for i, c in enumerate(cands):
        if c["line"] >= cands[best]["line"]:
            best = i
    return best


def r3_hybrid(cands):
    # R3：末行（line 最大）最右；line 最大即静态末行，不依赖 is_last_line 标记。
    return rightmost(cands)


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    rows = data["rows"]

    rules = {"R1_last_flag": [], "R2_rightmost": [], "R3_hybrid": []}
    per_q = []
    missed_gold = []
    wrong_pick = []

    for r in rows:
        cands = r["candidates"]
        if not cands:
            continue
        idx1 = r1_last_flag(cands)
        idx2 = [rightmost(cands)]
        idx3 = [r3_hybrid(cands)]

        for name, idxs in (("R1_last_flag", idx1), ("R2_rightmost", idx2),
                           ("R3_hybrid", idx3)):
            for i in idxs:
                if i is None:
                    continue
                rules[name].append({
                    "qid": r["qid"],
                    "idx": i,
                    "line": cands[i]["line"],
                    "rhs": cands[i]["rhs"],
                    "tier": tier(cands[i]),
                })

        # 题级 R3 内生末值对照（回套层）。
        i3 = r3_hybrid(cands)
        c3 = cands[i3]
        c3_tier = tier(c3)
        eq_gold_val = c3["val"] is not None and r["gold_final"] is not None and abs(c3["val"] - r["gold_final"]) < 1e-9
        eq_model_val = c3["val"] is not None and r["model_final"] is not None and abs(c3["val"] - r["model_final"]) < 1e-9
        per_q.append({
            "qid": r["qid"],
            "picked_idx": i3,
            "line": c3["line"],
            "rhs": c3["rhs"],
            "tier": c3_tier,
            "val_eq_gold_final": eq_gold_val,
            "val_eq_model_final": eq_model_val,
            "gold_final": r["gold_final"],
            "model_final": r["model_final"],
            "n_cand": len(cands),
        })

        # 漏 gold：eq_gold 候选未被 R3 覆盖。
        r3_vals = {(cands[i]["line"], cands[i]["rhs"]) for i in idx3}
        for i, c in enumerate(cands):
            if c["eq_gold"] and (c["line"], c["rhs"]) not in r3_vals:
                missed_gold.append({
                    "qid": r["qid"], "idx": i, "line": c["line"],
                    "rhs": c["rhs"], "tier": tier(c),
                })
        # 错选：R3 选中非 gold。
        if c3_tier != "gold_hit":
            wrong_pick.append({
                "qid": r["qid"], "idx": i3, "line": c3["line"],
                "rhs": c3["rhs"], "tier": c3_tier,
            })

    # 规则级归属汇总。
    def summ(lst):
        s = {"gold_hit": 0, "model_only": 0, "intermediate": 0, "total": len(lst)}
        for x in lst:
            s[x["tier"]] += 1
        return s

    rules_summary = {name: summ(lst) for name, lst in rules.items()}

    # 全候选池对账锚（与 808 P0 总数对账）。
    pool = sum(len(r["candidates"]) for r in rows)
    gold_pool = sum(1 for r in rows for c in r["candidates"] if c["eq_gold"])

    out = {
        "note": "内生识别只用位置特征；回套分层才用事后标签。R3 一题一个末值。",
        "pool_total_cand": pool,
        "pool_gold_hit": gold_pool,
        "rules_summary": rules_summary,
        "per_q_R3": per_q,
        "missed_gold": missed_gold,
        "wrong_pick": wrong_pick,
    }

    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    # 落盘三要件自检：写出再读回，断言非空、可解析、对账锚一致。
    back = json.load(open(OUT, encoding="utf-8"))
    assert back["pool_total_cand"] == pool, "池总数对账漂移"
    assert back["pool_gold_hit"] == gold_pool, "gold 池对账漂移"
    assert len(back["per_q_R3"]) == len(rows), "题数对账漂移"
    print("pool cand", pool, "gold", gold_pool)
    for name, s in rules_summary.items():
        print(name, s)
    print("missed_gold", len(missed_gold), "wrong_pick", len(wrong_pick))
    print("written", OUT)


if __name__ == "__main__":
    main()
