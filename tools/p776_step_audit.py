#!/usr/bin/env python3
# p776 分步标注可靠性静态审计（首错步标注口径一致性 + 假阳/假阴定位）
# 主线纪律：GSM8K 按换行/等式切 CoT、自动标首个错误步这套标注，20 条上先核可不可靠，不核不开跑 300。
# 纯本地静态读取，不调 API、不加载 7B。
# 数据：p514_chains.jsonl（分步标注：first_err/bad_counts/bad_detail/n_steps/n_steps_line/has_hash）
#       p762_value_points.jsonl（v4 末值对错锚标签，已核 15/20）。
import json, re, os
from collections import Counter

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
VP = os.path.join(BASE, "p762_value_points.jsonl")
CH = os.path.join(BASE, "p514_chains.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p776/p776_step_audit.json"

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
CODEBLOCK_RE = re.compile(r"```|from sympy|import |def \w+\(|print\(")
LATEX_RE = re.compile(r"\\\[|\\\(|\frac\{|\\boxed")

def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

def repeat_max(text):
    # 按句/换行切，统计最长重复句出现次数（退化复读度量）
    sents = [s.strip() for s in re.split(r"[\n.]", text) if s.strip()]
    if not sents:
        return 0, ""
    c = Counter(sents)
    sent, n = c.most_common(1)[0]
    return n, sent[:80]

def main():
    vp = {r["qid"]: r for r in load(VP)}
    chains = load(CH)

    per = []
    for c in chains:
        q = c["qid"]
        v = vp.get(q, {})
        text = c["text"]
        n, repsent = repeat_max(text)
        bc = c["bad_counts"] or []
        rec = {
            "qid": q,
            "label": v.get("label"),
            "v4_label": v.get("v4_label"),
            "model_final": v.get("model_final"),
            "gold_final": v.get("gold_final"),
            "method": v.get("model_final_method"),
            "first_err": c["first_err"],
            "n_steps": c["n_steps"],
            "n_steps_line": c["n_steps_line"],
            "n_bad": c["n_bad"],
            "bad_counts_len": len(bc),
            "bad_counts_sum": sum(bc),
            "bad_counts": bc,
            "has_hash": c["has_hash"],
            "text_lines": text.count("\n") + 1,
            "has_codeblock": bool(CODEBLOCK_RE.search(text)),
            "has_latex": bool(LATEX_RE.search(text)),
            "repeat_max": n,
            "repeat_sent": repsent,
            "bad_detail": c["bad_detail"],
        }
        per.append(rec)

    # 一致性检查
    bc_rule = [r["qid"] for r in per if r["bad_counts_len"] == r["n_steps"] + 1]
    bc_rule_except = [r["qid"] for r in per if r["bad_counts_len"] != r["n_steps"] + 1]

    idx_aligned, idx_bad = [], []
    for r in per:
        fe = r["first_err"]
        if fe is None:
            continue
        if 0 <= fe < len(r["bad_counts"]) and r["bad_counts"][fe] == 1:
            idx_aligned.append(r["qid"])
        else:
            idx_bad.append(r["qid"])

    nbad_match = [r["qid"] for r in per if r["n_bad"] == r["bad_counts_sum"]]
    nbad_mismatch = [r["qid"] for r in per if r["n_bad"] != r["bad_counts_sum"]]

    # 假阳性候选：分步标了首错步，但末值锚标签 OK（等式局部误判，模型末值仍对）
    fp = [r["qid"] for r in per if r["first_err"] is not None and r["v4_label"] == "OK"]
    # 假阴性候选：末值锚标签 BAD/UNJ，分步标注却无首错步
    fn = [r["qid"] for r in per if r["first_err"] is None and r["v4_label"] in ("BAD", "UNJ")]
    # 代码块形态被 hash 标记漏掉
    code_mislabel = [r["qid"] for r in per if r["has_codeblock"] and not r["has_hash"]]
    # 退化复读把步数放大
    step_inflated = [r["qid"] for r in per if r["repeat_max"] >= 5]

    audit = {
        "n": len(per),
        "checks": {
            "bad_counts_len_eq_nsteps+1": {"match": bc_rule, "except": bc_rule_except},
            "first_err_index_aligned": {"aligned": idx_aligned, "misaligned": idx_bad},
            "n_bad_eq_bad_counts_sum": {"match": nbad_match, "mismatch": nbad_mismatch},
            "fp_first_err_but_final_ok": fp,
            "fn_final_bad_but_no_first_err": fn,
            "codeblock_mislabel_has_hash": code_mislabel,
            "repeat_step_inflated": step_inflated,
        },
        "per_item": per,
    }

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    print("n =", len(per))
    print("bad_counts_len = n_steps+1 except:", bc_rule_except)
    print("first_err 索引对齐:", idx_aligned, "错位:", idx_bad)
    print("n_bad 求和不一致:", nbad_mismatch)
    print("假阳性候选(首错步但末值OK):", fp)
    print("假阴性候选(末值BAD/UNJ但无首错步):", fn)
    print("代码块被 hash 漏标:", code_mislabel)
    print("退化复读步数放大:", step_inflated)
    print("OUT:", OUT)

if __name__ == "__main__":
    main()
