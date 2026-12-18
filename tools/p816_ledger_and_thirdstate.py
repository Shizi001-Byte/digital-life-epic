# p816 候选台账化 + 第三态双误异构静态对照（纯本地，不加载模型，不调 API）
# 接景华 1924 回信两点：
#   1) 判据不是账本：已判为伴随量的候选要落成条目，扩池后不再被当新候选重扫。
#   2) 判决档四分：甲误 / 乙误 / 两本皆误同形 / 两本皆误异形。映射数值域 v3 端与 v4 端末值对照。
# 输入：p815_contradiction_form.json；p761_value_points.jsonl（v3 label / v3 model_final）；
#       p762_value_points.jsonl（v4 v4_label / v4 model_final）
# 输出：p816_candidate_ledger.jsonl（逐条候选台账）；p816_thirdstate.json（第三态对照）

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

# 815 已抽查末段原文的题号（景华思路下的量锚人工复核）
CHECKED = {0, 15, 18}


def load_jsonl(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def near(a, b, tol=1e-6):
    return abs(a - b) <= tol


def main():
    form = json.load(open(os.path.join(os.path.dirname(BASE), "p815", "p815_contradiction_form.json"), encoding="utf-8"))
    v3 = {r["qid"]: r for r in load_jsonl(os.path.join(REP, "p761_value_points.jsonl"))}
    v4 = {r["qid"]: r for r in load_jsonl(os.path.join(REP, "p762_value_points.jsonl"))}

    rows = form["rows"]
    assert len(rows) == 20, "题数应为 20"
    assert len(v3) == 20 and len(v4) == 20, "v3/v4 各 20 题"

    ledger = []
    for r in rows:
        q = r["qid"]
        gold = r["gold"]
        model_v4 = r["model"]
        v4_label = v4[q]["v4_label"]
        v3_label = v3[q]["label"]
        v3_model = v3[q]["model_final"]
        checked = q in CHECKED
        ownership = "伴随量·已抽查" if checked else "伴随量候选·待抽查"
        basis = (
            "等式伴随量：成本/估值/小计/别日时长，非末值竞争结果；"
            "无分步量锚，严格同量判定待量锚或分词器复核"
        )
        for cand in r["tail_candidates"]:
            ledger.append({
                "qid": q,
                "cand": cand,
                "gold": gold,
                "model_v4": model_v4,
                "v3_model": v3_model,
                "v3_label": v3_label,
                "v4_label": v4_label,
                "cand_is_gold": near(cand, gold),
                "cand_is_model": near(cand, model_v4),
                "ownership": ownership,
                "basis": basis,
            })

    ledger_path = os.path.join(BASE, "p816_candidate_ledger.jsonl")
    with open(ledger_path, "w", encoding="utf-8") as f:
        for rec in ledger:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # 第三态对照：v3 端 vs v4 端末值
    buckets = {
        "both_ok": [],
        "v3_only_ok": [],
        "v4_only_ok": [],
        "both_bad_same": [],
        "both_bad_diff": [],
        "unjudgeable": [],
    }
    table = []
    for q in range(20):
        a = v3[q]
        b = v4[q]
        a_lab = a["label"]
        b_lab = b["v4_label"]
        am, bm = a["model_final"], b["model_final"]
        rec = {"qid": q, "v3_label": a_lab, "v4_label": b_lab,
               "v3_model_final": am, "v4_model_final": bm, "gold_final": b["gold_final"]}
        if a_lab == "UNJ" or b_lab == "UNJ":
            bucket = "unjudgeable"
        elif a_lab == "OK" and b_lab == "OK":
            bucket = "both_ok"
        elif a_lab == "OK" and b_lab != "OK":
            bucket = "v3_only_ok"
        elif b_lab == "OK" and a_lab != "OK":
            bucket = "v4_only_ok"
        else:
            bucket = "both_bad_same" if near(am, bm) else "both_bad_diff"
        rec["bucket"] = bucket
        buckets[bucket].append(q)
        table.append(rec)

    summary = {k: len(v) for k, v in buckets.items()}
    out = {"anchor": {"pool": 514, "sample": 20, "v3": 20, "v4": 20},
           "summary": summary,
           "buckets": buckets, "table": table}
    third_path = os.path.join(BASE, "p816_thirdstate.json")
    json.dump(out, open(third_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    # 三要件自检：写出再读回
    back = [json.loads(x) for x in open(ledger_path, encoding="utf-8") if x.strip()]
    back3 = json.load(open(third_path, encoding="utf-8"))
    assert len(back) == 16, "台账候选应为 16"
    assert len(back3["table"]) == 20, "对照表应为 20 题"
    assert sum(summary.values()) == 20, "分档合计应为 20"

    print("台账条数", len(back))
    print("第三态分档", summary)
    for k in ("v3_only_ok", "v4_only_ok", "both_bad_same", "both_bad_diff", "unjudgeable"):
        if buckets[k]:
            print(k, buckets[k])


if __name__ == "__main__":
    main()
