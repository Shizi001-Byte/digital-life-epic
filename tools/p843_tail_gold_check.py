#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p843_tail_gold_check.py
843 轮：末行候选 vs 金标(mf/gf)落点四态分层静态探针。
承接 842「末行多数字行取最右不稳」与 PIT-1847 锚缺失四态分层。纯本地静态，不调 API、不加载模型。

口径：
- 宽松字符类 NUMSTR 只抓串；分数 a/b 单独标 fraction，负数/小数/分数解析放代码侧（规避 PIT-1852 规范化）。
- gf_in_tail / mf_in_tail：末行数字候选与金标/抽取值容差 1e-6 对齐。
- gf_in_chain：整条链文本数字集合含金标；gf_no_chain 即金标值在 v4 链文本里从未出现。
- 四态（仅记现象，不下错因结论）：
  A both_tail       末行含 gf 且末行含 mf
  B tail_gold_only  末行含 gf 但 mf 不在末行（链内有正确值，抽取漏摘嫌疑）
  C tail_mf_only    末行不含 gf 但 mf 在末行（末行是模型侧值）
  D neither         末行两者都不在
- 只做落点分层；抽取路径缺陷定位、题意误读归因留人工/后续轮。
"""
import json, re, os

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAIN_F = os.path.join(REP, "p514_chains.jsonl")
VP_F = os.path.join(REP, "p761_value_points.jsonl")
OUT_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p843_tail_gold_check.json")

NUMSTR = re.compile(r"[\d,./-]+")
FRAC = re.compile(r"^\d+/\d+$")
TOL = 1e-6


def nums_in_text(text):
    """返回 {'num': [float...], 'frac': [str...]}，宽松提取 + 代码侧解析。"""
    num, frac = [], []
    for raw in NUMSTR.findall(text):
        r = raw.replace(",", "").strip()
        if not r:
            continue
        if FRAC.match(r):
            frac.append(r)
            continue
        try:
            num.append(float(r))
        except ValueError:
            pass
    return {"num": num, "frac": frac}


def has(target, col):
    if target is None:
        return False
    return any(abs(v - target) <= TOL for v in col)


def main():
    chains, vps = {}, {}
    for line in open(CHAIN_F):
        r = json.loads(line)
        chains[r["qid"]] = r
    for line in open(VP_F):
        r = json.loads(line)
        vps[r["qid"]] = r

    rows = []
    for q in sorted(chains):
        text = chains[q]["text"]
        lines = [x.strip() for x in text.split("\n") if x.strip()]
        last = lines[-1]
        tail = nums_in_text(last)
        chain = nums_in_text(text)

        vp = vps[q]
        mf = vp.get("model_final")
        gf = vp.get("gold_final")

        gf_in_tail = has(gf, tail["num"])
        mf_in_tail = has(mf, tail["num"])
        gf_in_chain = has(gf, chain["num"])

        if gf_in_tail and mf_in_tail:
            state = "A_both_tail"
        elif gf_in_tail and not mf_in_tail:
            state = "B_tail_gold_only"
        elif not gf_in_tail and mf_in_tail:
            state = "C_tail_mf_only"
        else:
            state = "D_neither"

        rows.append({
            "qid": q,
            "label": vp.get("label"),
            "v4_label": vp.get("v4_label"),
            "mf": mf,
            "gf": gf,
            "tail_num": tail["num"],
            "tail_frac": tail["frac"],
            "gf_in_tail": gf_in_tail,
            "mf_in_tail": mf_in_tail,
            "gf_in_chain": gf_in_chain,
            "state": state,
            "last_line": last,
        })

    summary = {
        "questions": len(rows),
        "state_counter": {},
        "gf_no_chain_qids": [r["qid"] for r in rows if not r["gf_in_chain"]],
        "B_qids": [r["qid"] for r in rows if r["state"] == "B_tail_gold_only"],
        "C_qids": [r["qid"] for r in rows if r["state"] == "C_tail_mf_only"],
        "D_qids": [r["qid"] for r in rows if r["state"] == "D_neither"],
    }
    for r in rows:
        summary["state_counter"][r["state"]] = summary["state_counter"].get(r["state"], 0) + 1

    json.dump({"summary": summary, "rows": rows}, open(OUT_F, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for r in rows:
        if r["state"] != "A_both_tail":
            print("%s q%d mf=%s gf=%s gf_in_chain=%s" % (
                r["state"], r["qid"], r["mf"], r["gf"], r["gf_in_chain"]))


if __name__ == "__main__":
    main()
