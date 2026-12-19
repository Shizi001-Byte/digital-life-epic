# -*- coding: utf-8 -*-
# p835_evidence_dedup_audit.py
# 接景华 1943 三条，对 834 五道人工分层台账做静态自查。
# 口径：只记现象与锚命中状态，脚本不下错因结论；档位/错层仍属人工复核标注。
# 分母全部写明：题数 5、档位 3、note 条数 5、obs 条数 5、题对 10、形态族 3。

import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
EVID = os.path.join(os.path.dirname(BASE), "p834", "p834_evidence_trace.json")
CHAINS = os.path.join(REPORTS, "p514_chains.jsonl")

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
# 通道/代码术语词，不锚回题内对象
TERM_WORDS = {"CHAIN", "sympy", "Rational", "None", "True", "False"}


def norm(s):
    s = s.lower().strip()
    s = s.replace(",", "")
    return re.sub(r"\s+", " ", s)


def bigrams(s):
    s = norm(s)
    return set(s[i:i + 2] for i in range(len(s) - 1)) if len(s) > 1 else set()


def jaccard(a, b):
    x, y = bigrams(a), bigrams(b)
    if not x or not y:
        return 0.0
    return len(x & y) / len(x | y)


def load_chains():
    out = {}
    with open(CHAINS, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            out[r["qid"]] = r
    return out


def classify(tok, ev_low, full_low, q_low, ext_values):
    if tok in ev_low:
        return "ev_hit"
    if tok in full_low:
        return "chain_text_only"  # 链文有，证据行没摘（末行/漏摘缺口）
    if tok in q_low:
        return "question_only"
    if any(abs(float(tok) - v) < 1e-9 for v in ext_values):
        return "external_anchor"  # 金标/模型末值引用，链文本不该有
    return "neither"


def main():
    d = json.load(open(EVID, encoding="utf-8"))
    chains = d["chains"]
    full = load_chains()

    def lines(name):
        with open(os.path.join(REPORTS, name), encoding="utf-8") as f:
            return sum(1 for _ in f)

    anchors = {
        "chains": lines("p514_chains.jsonl"),
        "v3": lines("p761_value_points.jsonl"),
        "v4": lines("p762_value_points.jsonl"),
        "bad_unj": len(chains),
    }

    records = []
    shape_groups = {}

    for it in chains:
        m = it["manual"]
        ev_lines = m["evidence_text"]
        ev_text = "\n".join(x["text"] for x in ev_lines)
        q = it["question"]
        note = m["note"]
        obs = m["obs_layer"]

        ev_low = norm(ev_text)
        full_low = norm(full[it["qid"]]["text"])
        q_low = norm(q)
        ext_values = []
        for v in (it["gold_final"], it["model_final"]):
            if v is not None:
                ext_values.append(float(v))

        nums = NUM_RE.findall(note)
        words = [w for w in WORD_RE.findall(note) if len(w) > 2 and w not in TERM_WORDS]

        num_state = [(t, classify(t, ev_low, full_low, q_low, ext_values)) for t in nums]
        word_state = [(w, classify(w, ev_low, full_low, q_low, ext_values)) for w in words]

        # 末行答案句是否被摘入证据行
        full_lines = full[it["qid"]]["text"].split("\n")
        tail_line = full_lines[-1]
        tail_in = any(norm(x["text"]) == norm(tail_line) for x in ev_lines)

        if "不可判" in obs:
            family = "unjudgeable"
        elif "口径" in obs or "边界" in obs:
            family = "calc_caliber"
        else:
            family = "problem_comprehension"
        shape_groups.setdefault(family, []).append(
            {"qid": it["qid"], "tier": m["tier"]})

        records.append({
            "qid": it["qid"],
            "tier": m["tier"],
            "family": family,
            "note": note,
            "obs": obs,
            "num_anchor": num_state,
            "word_anchor": word_state,
            "tail_line_in_evidence": tail_in,
            "tail_line": tail_line,
            "missing_tail_line": not tail_in,
        })

    note_pairs = []
    for i in range(len(records)):
        for j in range(i + 1, len(records)):
            a, b = records[i], records[j]
            note_pairs.append({
                "pair": [a["qid"], b["qid"]],
                "note_jaccard": round(jaccard(a["note"], b["note"]), 3),
                "obs_jaccard": round(jaccard(a["obs"], b["obs"]), 3),
            })

    phrase_re = re.compile(r"[一-鿿]{2,}")
    phrase_count = {}
    for r in records:
        for ph in set(phrase_re.findall(r["note"])):
            phrase_count[ph] = phrase_count.get(ph, 0) + 1
    reused = {ph: n for ph, n in phrase_count.items() if n >= 2}

    mixed = {}
    for fam, members in shape_groups.items():
        tiers = sorted(set(x["tier"] for x in members))
        mixed[fam] = {"members": members, "tiers": tiers, "mixed": len(tiers) > 1}

    out = {
        "rule": "锚命中分 ev_hit/chain_text_only/question_only/external_anchor/neither；chain_text_only 指链文有但证据行漏摘；external_anchor 为金标或模型末值引用，链文本不该有；脚本不下错因结论。",
        "anchors": anchors,
        "denominators": {"questions": 5, "tiers": 3, "notes": 5, "obs": 5, "note_pairs": 10, "shape_families": 3},
        "records": records,
        "note_pairs": note_pairs,
        "reused_phrases_in_notes": reused,
        "shape_mix_check": mixed,
    }

    json.dump(out, open(os.path.join(BASE, "p835_evidence_dedup_audit.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("anchors:", anchors)
    for r in records:
        print("q%d [%s] tail_in=%s" % (r["qid"], r["tier"], r["tail_line_in_evidence"]))
        print("   num:", r["num_anchor"])
        print("   word:", r["word_anchor"])
    print("max note Jaccard:", max(p["note_jaccard"] for p in note_pairs))
    print("reused phrases:", reused)
    print("mixed families:", {k: v["mixed"] for k, v in mixed.items()})


if __name__ == "__main__":
    main()
