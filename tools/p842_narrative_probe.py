#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p842_narrative_probe.py
842 轮：末行叙述句答案形态普查静态探针。
承接 PIT-1854 兜底关键词盲区。纯本地静态，不调 API、不加载模型。

口径：
- 末行三分类：eq_line（含 =）/ answer_mark（无 =，含 answer/boxed/correct answer）/ narr_plain（其余）。
- 末行数字候选只用宽松字符类 NUMSTR，分数 a/b 单独标 fraction；负数/小数/分数解析放代码侧。
- 邻近回退：取倒数第 2 行（必要时第 3 行），抽等式 = 后第一个数字串作为 backoff 候选。
- 对照 mf/gf，容差 1e-6；只记现象与对齐关系，不下"规则可靠"结论。
"""
import json, re, os, sys

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAIN_F = os.path.join(REP, "p514_chains.jsonl")
VP_F = os.path.join(REP, "p761_value_points.jsonl")
OUT_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p842_narrative_probe.json")

NUMSTR = re.compile(r"[\d,./-]+")
ANSWER_KW = re.compile(r"answer|boxed|correct answer", re.I)
FRAC = re.compile(r"^\d+/\d+$")
TOL = 1e-6


def to_num(tok):
    """宽松串转 float；分数 a/b 不归 float，返回 (None, 'fraction')；其余 (float, 'num')。"""
    tok = tok.replace(",", "").strip()
    if not tok:
        return None, "empty"
    if FRAC.match(tok):
        return None, "fraction"
    try:
        return float(tok), "num"
    except ValueError:
        return None, "unparsable"


def nums_in_line(line):
    """返回 [(raw, value, kind)]，只做宽松提取与代码侧解析。"""
    out = []
    for raw in NUMSTR.findall(line):
        val, kind = to_num(raw)
        out.append({"raw": raw, "value": val, "kind": kind})
    return out


def backoff_eq_value(line):
    """抽等式 = 后第一个可解析数字；无 = 返回 None。"""
    if "=" not in line:
        return None, None
    after = line.split("=")[-1]
    cands = nums_in_line(after)
    for c in cands:
        if c["kind"] == "num":
            return c["value"], c["raw"]
    return None, None


def main():
    chains = {}
    for line in open(CHAIN_F):
        r = json.loads(line)
        chains[r["qid"]] = r
    vps = {}
    for line in open(VP_F):
        r = json.loads(line)
        vps[r["qid"]] = r

    rows = []
    for q in sorted(chains):
        text = chains[q]["text"]
        lines = [x.strip() for x in text.split("\n") if x.strip()]
        last = lines[-1]
        prev2 = lines[-2] if len(lines) >= 2 else ""
        prev3 = lines[-3] if len(lines) >= 3 else ""

        if "=" in last:
            tail_kind = "eq_line"
        elif ANSWER_KW.search(last):
            tail_kind = "answer_mark"
        else:
            tail_kind = "narr_plain"

        tail_cands = nums_in_line(last)
        tail_nums = [c["value"] for c in tail_cands if c["kind"] == "num"]
        tail_frac = [c["raw"] for c in tail_cands if c["kind"] == "fraction"]

        bo_val, bo_raw = None, None
        bo_line = None
        for cand_line, tag in ((prev2, "L-2"), (prev3, "L-3")):
            v, raw = backoff_eq_value(cand_line)
            if v is not None:
                bo_val, bo_raw, bo_line = v, raw, tag
                break

        vp = vps[q]
        mf = vp.get("model_final")
        gf = vp.get("gold_final")

        def aligned(v):
            if v is None or mf is None:
                return None
            return abs(v - mf) <= TOL

        rows.append({
            "qid": q,
            "label": vp.get("label"),
            "v4_label": vp.get("v4_label"),
            "mf": mf,
            "gf": gf,
            "p761_method": vp.get("model_final_method"),
            "tail_kind": tail_kind,
            "last_line": last,
            "tail_numbers": tail_cands,
            "tail_nums": tail_nums,
            "tail_fraction": tail_frac,
            "tail_multi_num": len(tail_nums) > 1,
            "backoff": {"line": bo_line, "raw": bo_raw, "value": bo_val},
            "tail_align_mf": aligned(tail_nums[-1] if tail_nums else None),
            "backoff_align_mf": aligned(bo_val),
        })

    summary = {
        "questions": len(rows),
        "tail_kind_counter": {},
        "narr_plain_qids": [r["qid"] for r in rows if r["tail_kind"] == "narr_plain"],
        "tail_align_counter": {},
        "backoff_align_counter": {},
    }
    for r in rows:
        summary["tail_kind_counter"][r["tail_kind"]] = summary["tail_kind_counter"].get(r["tail_kind"], 0) + 1
        ta = "align" if r["tail_align_mf"] else ("none" if r["tail_align_mf"] is None else "mismatch")
        summary["tail_align_counter"][ta] = summary["tail_align_counter"].get(ta, 0) + 1
        ba = "align" if r["backoff_align_mf"] else ("none" if r["backoff_align_mf"] is None else "mismatch")
        summary["backoff_align_counter"][ba] = summary["backoff_align_counter"].get(ba, 0) + 1

    json.dump({"summary": summary, "rows": rows}, open(OUT_F, "w"), ensure_ascii=False, indent=1)

    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for r in rows:
        if r["tail_kind"] == "narr_plain":
            print("narr_plain q%d mf=%s gf=%s tail=%s backoff=%s tailAlign=%s backoffAlign=%s" % (
                r["qid"], r["mf"], r["gf"], r["tail_nums"],
                r["backoff"]["value"], r["tail_align_mf"], r["backoff_align_mf"]))


if __name__ == "__main__":
    main()
