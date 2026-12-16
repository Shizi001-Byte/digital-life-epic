#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p773 同值重复位置核查（接景华 1877「切分账」补充的核对口径缺口）。

背景：现有末值核对只做「抠出的 mf 是否在末行数字集合里」，挡得住
「抠出来的数不在原文」，挡不住「抠出来的数在原文、但不是答案那个位置」。
本脚本在现有 20 条 v4 旧链重放数据上静态核查：
  - gold 值在链正文出现几次、末句是否出现
  - model 值在链正文出现几次、末句是否出现
  - model 值出现 >=2 次记 dup_loc；gold 值 0 次记 gold_absent

纯本地静态读取，不加载模型、不调云端 API。
输入：p762_value_points.jsonl（对齐后的 gold/model/method）、p514_chains.jsonl（正文 text）
输出：p773_dup_location.json
"""
import json, re, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
VP = os.path.join(BASE, "p762_value_points.jsonl")
CH = os.path.join(BASE, "p514_chains.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p773_dup_location.json")

# 剥千分位逗号：65,000 -> 65000（PIT-1778）
COMMA = re.compile(r"(\d),(?=\d{3}\b)")
NUM = re.compile(r"\d+(?:\.\d+)?")


def norm(v):
    """规整末值为可比字符串：70000.0 -> '70000'；15.5 -> '15.5'。"""
    if v is None:
        return None
    f = float(v)
    if f == int(f):
        return str(int(f))
    return ("%g" % f)


def occurrences(text, target):
    """返回 (次数, 位置列表, 末句是否命中)。"""
    if target is None:
        return 0, [], False
    cleaned = COMMA.sub(r"\1", text)
    hits = []
    for m in NUM.finditer(cleaned):
        try:
            val = float(m.group())
        except ValueError:
            continue
        if ("%g" % val) == target or str(val) == target:
            hits.append(m.start())
    tail = cleaned.strip().splitlines()[-1] if cleaned.strip() else ""
    tail_hit = target in tail.replace(",", "")
    return len(hits), hits, tail_hit


def main():
    rows = [json.loads(l) for l in open(VP)]
    chains = {c["qid"]: c["text"] for c in (json.loads(l) for l in open(CH))}

    result = []
    for x in rows:
        qid = x["qid"]
        text = chains.get(qid, "")
        gold = norm(x.get("gold_final"))
        model = norm(x.get("model_final"))
        g_n, g_pos, g_tail = occurrences(text, gold)
        m_n, m_pos, m_tail = occurrences(text, model)
        flags = []
        if m_n >= 2:
            flags.append("dup_loc")
        if g_n == 0:
            flags.append("gold_absent")
        result.append({
            "qid": qid,
            "v4_label": x.get("v4_label"),
            "method": x.get("model_final_method"),
            "gold": gold, "model": model,
            "gold_n": g_n, "gold_pos": g_pos, "gold_tail": g_tail,
            "model_n": m_n, "model_pos": m_pos, "model_tail": m_tail,
            "flags": flags,
        })

    summary = {
        "n": len(result),
        "dup_loc": [r["qid"] for r in result if "dup_loc" in r["flags"]],
        "gold_absent": [r["qid"] for r in result if "gold_absent" in r["flags"]],
        "model_n_ge2": {str(r["qid"]): r["model_n"] for r in result if r["model_n"] >= 2},
    }
    out = {"summary": summary, "rows": result}
    with open(OUT, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("n =", summary["n"])
    print("dup_loc (model 值出现>=2次):", summary["dup_loc"])
    print("gold_absent (金标不在模型链):", summary["gold_absent"])
    print("model_n 分布:", summary["model_n_ge2"])
    for r in result:
        print(r["qid"], r["v4_label"], "g", r["gold"], "n=", r["gold_n"],
              "m", r["model"], "n=", r["model_n"], r["flags"])


if __name__ == "__main__":
    main()
