# p909 错误步标注 vs 末值对错金标 交叉混淆表（20 题，静态，纯代码侧，无正则）
# 主线 B 命题：本地核查「自动标首个错误步」这套标注在 20 条上到底可不可靠。
# 报警来源 p514_chains.jsonl：n_bad>0 即 first_err 非 None（脚本内校验两口径等价）。
# 金标来源 p761/p762 value_points.jsonl：v4_label（末值尺 v5 已核 15/20）为主口径，
#   v3 label 为对照口径；UNJ/None 单列不可判桶，不并入对错组（PIT-1842）。
# 2x2：TP 金标BAD且报警；FN 金标BAD未报警；FP 金标OK报警；TN 金标OK未报警。
# 不扫阈值、不做显著性推断；n=19 不外推为泛化可靠性。
import json
import os

# 权威 reports 目录（脚本随产物落本地项目目录，读数 json 写权威库）
ROOT = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"


def load_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def code_label(v):
    # BAD->1(错) OK->0(对) UNJ/None->None 不可判
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def phi(tp, fn, fp, tn):
    n = tp + fn + fp + tn
    if n == 0:
        return None
    denom = (tp + fn) * (tp + fp) * (tn + fp) * (tn + fn)
    if denom == 0:
        return None
    return (tp * tn - fp * fn) / (denom ** 0.5)


def metrics(tp, fn, fp, tn):
    n = tp + fn + fp + tn
    m = {"n": n, "TP": tp, "FN": fn, "FP": fp, "TN": tn}
    m["recall"] = tp / (tp + fn) if (tp + fn) > 0 else None
    m["precision"] = tp / (tp + fp) if (tp + fp) > 0 else None
    m["specificity"] = tn / (tn + fp) if (tn + fp) > 0 else None
    m["accuracy"] = (tp + tn) / n if n > 0 else None
    m["miss_rate"] = fn / (fn + tp) if (fn + tp) > 0 else None
    m["false_alarm"] = fp / (fp + tn) if (fp + tn) > 0 else None
    m["phi"] = phi(tp, fn, fp, tn)
    return m


def build_table(rows, key_label, judgeable_key):
    # rows: list of dict qid/label/v4_label/n_bad/first_err/alarm
    tp = fn = fp = tn = 0
    unjudge = []
    detail = []
    for r in rows:
        gold = code_label(r[key_label])
        alarm = bool(r["alarm"])
        judgeable = r.get(judgeable_key) is not None
        if gold is None or not judgeable:
            # UNJ 标签或 mf=None（分数形态不可判）单列，不并入对错组（PIT-1842）
            unjudge.append(r["qid"])
            bucket = "UNJ"
        elif gold == 1 and alarm:
            tp += 1
            bucket = "TP"
        elif gold == 1 and not alarm:
            fn += 1
            bucket = "FN"
        elif gold == 0 and alarm:
            fp += 1
            bucket = "FP"
        else:
            tn += 1
            bucket = "TN"
        detail.append({"qid": r["qid"], "gold": r[key_label], "alarm": alarm,
                        "n_bad": r["n_bad"], "first_err": r["first_err"], "bucket": bucket})
    return metrics(tp, fn, fp, tn), detail, unjudge


def main():
    p514 = {int(d["qid"]): d for d in load_jsonl(os.path.join(ROOT, "p514_chains.jsonl"))}
    p761 = {int(d["qid"]): d for d in load_jsonl(os.path.join(ROOT, "p761_value_points.jsonl"))}
    p762 = {int(d["qid"]): d for d in load_jsonl(os.path.join(ROOT, "p762_value_points.jsonl"))}

    qids = sorted(p514.keys())
    rows = []
    eq_check = {"both_none": 0, "both_alarm": 0, "mismatch": 0}
    for q in qids:
        a = p514[q]
        n_bad = int(a.get("n_bad", 0))
        fe = a.get("first_err", None)
        alarm_nbad = n_bad > 0
        alarm_fe = fe is not None
        if alarm_nbad != alarm_fe:
            eq_check["mismatch"] += 1
        elif alarm_nbad:
            eq_check["both_alarm"] += 1
        else:
            eq_check["both_none"] += 1
        b61 = p761.get(q, {})
        b62 = p762.get(q, {})
        rows.append({
            "qid": q,
            "n_bad": n_bad,
            "first_err": fe,
            "alarm": alarm_nbad,
            "v4_label": b62.get("v4_label", b61.get("v4_label")),
            "label_v3": b61.get("label"),
            "mf_61": b61.get("model_final"),
            "gf_61": b61.get("gold_final"),
            "mf_62": b62.get("model_final"),
            "gf_62": b62.get("gold_final"),
        })

    # 主口径：v4_label（mf_62 可判）；对照口径：v3 label（mf_61 可判）
    main_m, main_detail, main_unj = build_table(rows, "v4_label", "mf_62")
    v3_m, v3_detail, v3_unj = build_table(rows, "label_v3", "mf_61")

    out = {
        "script": "p909_annotation_confusion_matrix.py",
        "n_questions": len(qids),
        "alarm_rule": "n_bad>0 (first_err 非 None 等价校验)",
        "label_rule": "v4_label 主口径；label_v3 对照；UNJ/None 单列",
        "eq_check_nbad_vs_first_err": eq_check,
        "main_v4": {"metrics": main_m, "unjudge_qid": main_unj, "detail": main_detail},
        "control_v3": {"metrics": v3_m, "unjudge_qid": v3_unj, "detail": v3_detail},
        "fp_qid": [d["qid"] for d in main_detail if d["bucket"] == "FP"],
        "fn_qid": [d["qid"] for d in main_detail if d["bucket"] == "FN"],
        "tp_qid": [d["qid"] for d in main_detail if d["bucket"] == "TP"],
        "tn_qid": [d["qid"] for d in main_detail if d["bucket"] == "TN"],
    }

    out_path = os.path.join(ROOT, "p909_annotation_confusion_matrix.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("eq_check:", eq_check)
    print("main_v4 metrics:", json.dumps(main_m, ensure_ascii=False))
    print("main_v4 unjudge:", main_unj)
    print("FP:", out["fp_qid"], "FN:", out["fn_qid"], "TP:", out["tp_qid"], "TN:", out["tn_qid"])
    print("control_v3 metrics:", json.dumps(v3_m, ensure_ascii=False))
    print("control_v3 unjudge:", v3_unj)
    print("written:", out_path)


if __name__ == "__main__":
    main()
