# -*- coding: utf-8 -*-
# p836_tail_coverage_recheck.py
# 接 835 末行答案句覆盖自查，复核 835 整行全等判据本身是否过严。
# 口径：末行整行全等之外，另查末行答案值是否已进证据文本；三分类 tail_full / tail_partial / tail_value_missing。
# 另查金标末值是否误进链内证据（假锚风险），模型末值是否进链内证据。
# 只记现象与覆盖状态，脚本不下错因结论；档位与错层仍属人工复核标注。
# 分母：题数 5（834 台账仅覆盖 bad/unj 五道），链文 20。

import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
EVID = os.path.join(os.path.dirname(BASE), "p834", "p834_evidence_trace.json")
CHAINS = os.path.join(REPORTS, "p514_chains.jsonl")

NUM_RE = re.compile(r"\d+(?:\.\d+)?")


def norm(s):
    s = s.lower().strip().replace(",", "")
    return re.sub(r"\s+", " ", s)


def nums(s):
    s = s.replace("$", "").replace(",", "")
    return [round(float(x), 6) for x in NUM_RE.findall(s)]


def load_chains():
    out = {}
    with open(CHAINS, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            out[r["qid"]] = r
    return out


def main():
    d = json.load(open(EVID, encoding="utf-8"))
    chains = d["chains"]
    full = load_chains()

    def line_count(name):
        with open(os.path.join(REPORTS, name), encoding="utf-8") as f:
            return sum(1 for _ in f)

    anchors = {"chains": line_count("p514_chains.jsonl"), "bad_unj": len(chains)}

    records = []
    false_neg = []
    false_pos = []

    for it in chains:
        q = it["qid"]
        m = it["manual"]
        ev_lines = m["evidence_text"]
        ev_text = "\n".join(x["text"] for x in ev_lines)
        evnums = set(nums(ev_text))

        full_lines = full[q]["text"].split("\n")
        tail_line = full_lines[-1].strip()
        tail_nums = nums(tail_line)
        missing = [v for v in tail_nums if v not in evnums]

        tail_full_line = any(norm(x["text"]) == norm(tail_line) for x in ev_lines)

        if tail_full_line and not missing:
            cls = "tail_full"
        elif not tail_full_line and not missing:
            cls = "tail_partial"
        else:
            cls = "tail_value_missing"

        gold = None if it["gold_final"] is None else round(float(it["gold_final"]), 6)
        model = None if it["model_final"] is None else round(float(it["model_final"]), 6)
        gold_in_ev = gold in evnums if gold is not None else None
        model_in_ev = model in evnums if model is not None else None

        # 835 旧判据：整行全等
        old_tail_in = tail_full_line
        # 假阴性：旧判据判未摘，本轮看出行或值已进
        if (not old_tail_in) and cls in ("tail_full", "tail_partial"):
            false_neg.append(q)
        # 假阳性：旧判据判已摘，本轮看值缺
        if old_tail_in and cls == "tail_value_missing":
            false_pos.append(q)

        records.append({
            "qid": q,
            "label": it["label"],
            "v4_label": it["v4_label"],
            "gold_final": it["gold_final"],
            "model_final": it["model_final"],
            "tail_line": tail_line,
            "tail_nums": tail_nums,
            "evidence_lines": m["evidence_lines"],
            "tail_class": cls,
            "tail_nums_missing": missing,
            "gold_in_evidence": gold_in_ev,
            "model_in_evidence": model_in_ev,
            "old_tail_line_in_evidence": old_tail_in,
        })

    out = {
        "rule": "末行覆盖三分类：tail_full 整行且值都在证据；tail_partial 整行不在但值已进（835 整行全等判据过严候选）；tail_value_missing 值有缺失。金标末值进链内证据记 gold_in_evidence 假锚风险。分数形态答案两端尺子不一致另记挂起，不在本脚本判对错。",
        "anchors": anchors,
        "records": records,
        "false_negative_qids": false_neg,
        "false_positive_qids": false_pos,
        "class_counts": {
            k: sum(1 for r in records if r["tail_class"] == k)
            for k in ("tail_full", "tail_partial", "tail_value_missing")
        },
    }

    json.dump(out, open(os.path.join(BASE, "p836_tail_coverage_recheck.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("anchors:", anchors)
    for r in records:
        print("q%d [%s] class=%s missing=%s gold_in_ev=%s old_tail_in=%s" % (
            r["qid"], r["label"], r["tail_class"], r["tail_nums_missing"],
            r["gold_in_evidence"], r["old_tail_line_in_evidence"]))
    print("class counts:", out["class_counts"])
    print("false negatives:", false_neg)
    print("false positives:", false_pos)


if __name__ == "__main__":
    main()
