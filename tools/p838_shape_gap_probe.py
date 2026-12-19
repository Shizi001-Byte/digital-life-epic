# -*- coding: utf-8 -*-
# p838_shape_gap_probe.py
# 末值形态 × vp 落点缺口普查（纯本地静态，不调 API、不加载模型）。
# 背景：837 收口「跨载体频次 vs 本侧常例」边界；本轮把挂起的「分数/百分号/除法算式/叙述句」
# 形态规则覆盖缺口落成可回查台账：金标侧与模型链侧分别按末值文本形态分类，
# 再对照现有 vp 数值集合是否采到 gold / model_final，缺口按形态归类。
# 口径声明：
#   1. 金标末值文本来自 q509_pool.pure[k] 的 answer 末行（#### 之后），不是 gsm8k_test 行序。
#   2. 模型末行文本来自 p514_chains.jsonl 的 text 最后一条非空行。
#   3. vp 落点只做数值容差比对（1e-6），None 不比对；角色/题意归属不在本脚本判。
#   4. 形态标签是观察分类，不等于错因；截断/叙述句/分数/百分号/除法算式/boxed/answer壳/裸整数。
# 分母：题数 20；载体 v3=p761，v4=p762。

import json
import os
import re
import sys

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPORTS)

import q509_pool as QP

D = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")
FRAC = re.compile(r"\d+(?:\.\d+)?\s*/\s*\d+(?:\.\d+)?")
PCT = re.compile(r"\d+(?:\.\d+)?%")
BOXED = re.compile(r"\\boxed\{([^}]+)\}")
ANSWER_MARK = re.compile(r"answer is|correct answer|answer:")
ARITH_EQ = re.compile(r"=\s*\$?\d")


def r6(x):
    return None if x is None else round(float(x), 6)


def load(name):
    out = {}
    with open(os.path.join(REPORTS, name), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            out[d["qid"]] = d
    return out


def gold_shape(tail):
    t = tail.strip()
    if PCT.search(t):
        return "percent"
    if FRAC.search(t):
        return "fraction"
    if re.match(r"^-?\d+(?:,\d{3})*(?:\.\d+)?$", t):
        return "integer" if "." not in t else "decimal"
    return "mixed_text"


def model_shape(last_line):
    t = last_line.strip()
    if not t:
        return "empty"
    if BOXED.search(t):
        return "boxed"
    if PCT.search(t):
        return "percent"
    if FRAC.search(t):
        # 除法算式 a/b = c 与纯分数 a/b 分开
        return "division_expr" if ARITH_EQ.search(t) else "fraction"
    if ANSWER_MARK.search(t):
        return "answer_mark"
    if ARITH_EQ.search(t):
        return "arith_line"
    # 末行被截断（末尾不是终止标点，也没有 answer 标记）
    if not re.search(r"[.$)]\s*$", t):
        return "truncated"
    return "narrative"


def vp_set(rec):
    return {r6(v["value"]) for v in rec["vp"]}


def text_num_hits(text, target):
    # 返回目标数值命中的行号集合（1-indexed），区分末行命中与非末行命中；只记位置不判角色。
    g = r6(target)
    if g is None:
        return None, []
    hits = []
    lines = text.split("\n")
    for i, ln in enumerate(lines, 1):
        for x in D.findall(ln):
            x = x.replace("$", "").replace(",", "")
            try:
                v = round(float(x), 6)
            except ValueError:
                continue
            if abs(v - g) <= 1e-6:
                hits.append(i)
                break
    return g is not None, hits


def hit(vs, target):
    g = r6(target)
    if g is None:
        return None
    return any(abs(x - g) <= 1e-6 for x in vs)


def main():
    v3 = load("p761_value_points.jsonl")
    v4 = load("p762_value_points.jsonl")
    chains = {}
    with open(os.path.join(REPORTS, "p514_chains.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            chains[d["qid"]] = d["text"]

    records = []
    shape_counter = {}
    gap_counter = {}

    for k in range(20):
        qp = QP.pure[k]
        gold_tail = qp["answer"].split("####")[-1].strip()
        g_shape = gold_shape(gold_tail)

        text = chains.get(k, "")
        last_line = [x for x in text.strip().split("\n") if x.strip()][-1] if text.strip() else ""
        m_shape = model_shape(last_line)

        a, b = v3[k], v4[k]
        sa, sb = vp_set(a), vp_set(b)
        gold = a["gold_final"]
        model = a["model_final"]

        v3_gold_hit, v4_gold_hit = hit(sa, gold), hit(sb, gold)
        v3_model_hit, v4_model_hit = hit(sa, model), hit(sb, model)

        nonempty = [i for i, ln in enumerate(text.split("\n"), 1) if ln.strip()]
        last_line_no = nonempty[-1] if nonempty else 0
        _, g_lines = text_num_hits(text, gold)
        _, m_lines = text_num_hits(text, model)
        gold_pres = last_line_no in g_lines
        model_pres = last_line_no in m_lines
        gold_same_value = bool(g_lines) and not gold_pres
        model_same_value = bool(m_lines) and not model_pres

        # 缺口归类：先分「末行文本存在」与「vp 收录」两层，避免把采集漏摘记成模型缺值。
        #   collect_miss  = 末行存在但 vp 未收录（规则覆盖缺口）
        #   absent_chain = 末行也找不到（锚洞/模型错/截断误切）
        #   same_value   = 仅非末行命中（题干中间量/变量赋值同值撞车嫌疑，角色判定留人工）
        gap = []
        if gold_same_value:
            gap.append("gold_same_value_candidate")
        elif not gold_pres:
            gap.append("gold_absent_chain")
        elif v3_gold_hit is False and v4_gold_hit is False:
            gap.append("gold_collect_miss")
        if model is not None:
            if model_same_value:
                gap.append("model_same_value_candidate")
            elif not model_pres:
                gap.append("model_absent_chain")
            elif v3_model_hit is False and v4_model_hit is False:
                gap.append("model_collect_miss")
        if m_shape in ("fraction", "percent", "division_expr"):
            gap.append("shape_" + m_shape)
        if m_shape == "truncated":
            gap.append("shape_truncated")

        shape_counter[m_shape] = shape_counter.get(m_shape, 0) + 1
        for g in gap:
            gap_counter[g] = gap_counter.get(g, 0) + 1

        records.append({
            "qid": k,
            "label": a["label"],
            "v4_label": a["v4_label"],
            "gold_text": gold_tail,
            "gold_shape": g_shape,
            "model_final": model,
            "model_last_line": last_line[:160],
            "model_shape": m_shape,
            "vp_n_v3": a["n_vp"],
            "vp_n_v4": b["n_vp"],
            "gold_hit": {"v3": v3_gold_hit, "v4": v4_gold_hit},
            "model_hit": {"v3": v3_model_hit, "v4": v4_model_hit},
            "gold_last_line_present": gold_pres,
            "model_last_line_present": model_pres,
            "gold_hit_lines": g_lines,
            "model_hit_lines": m_lines,
            "gap": gap,
        })

    out = {
        "rule": "形态为观察分类不等于错因；vp 落点数值容差 1e-6；None 不比对；分数/百分号/除法算式缺口归规则覆盖侧，叙述句与截断另列。",
        "anchors": {"questions": 20, "carriers": ["v3 p761", "v4 p762"]},
        "gold_shape_counter": {},
        "model_shape_counter": shape_counter,
        "gap_counter": gap_counter,
        "records": records,
    }
    for r in records:
        out["gold_shape_counter"][r["gold_shape"]] = out["gold_shape_counter"].get(r["gold_shape"], 0) + 1

    json.dump(out, open(os.path.join(BASE, "p838_shape_gap_probe.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("anchors:", out["anchors"])
    print("gold shapes:", out["gold_shape_counter"])
    print("model shapes:", out["model_shape_counter"])
    print("gaps:", gap_counter)
    for r in records:
        print("q%d [%s/%s] gold=%s(%s) model=%s shape=%s goldHit=%s modelHit=%s gLines=%s mLines=%s gap=%s" % (
            r["qid"], r["label"], r["v4_label"], r["gold_text"], r["gold_shape"],
            r["model_final"], r["model_shape"], r["gold_hit"], r["model_hit"],
            r["gold_hit_lines"], r["model_hit_lines"], r["gap"]))


if __name__ == "__main__":
    main()
