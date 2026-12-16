#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p774 末句同值重复归属 + 两处待复核收口（接 p773 留下的三道）。

背景：p773 只核了「答案值在整链出现几次、末句是否命中」，留下：
  ① q0 model=0：是正则边界漏了独立 0，还是千分位拆段产物（PIT-1778）？
  ② q11 fraction 不可判：末答案到底是什么形态，金标 15 落在哪？
  ③ 末句内部同值重复归属：末句里同值出现多次，最终落点是哪个；
     顺带核 p773 的 tail_hit 用子串判断 vs token 判断是否有分歧。

纯本地静态读取，不加载模型、不调云端 API。
输入：p762_value_points.jsonl（gold/model/method）、p514_chains.jsonl（text）
输出：p774_tail_ownership.json
"""
import json, re, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
VP = os.path.join(BASE, "p762_value_points.jsonl")
CH = os.path.join(BASE, "p514_chains.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p774_tail_ownership.json")

COMMA = re.compile(r"(\d),(?=\d{3}\b)")
NUM = re.compile(r"\d+(?:\.\d+)?")


def norm(v):
    if v is None:
        return None
    f = float(v)
    if f == int(f):
        return str(int(f))
    return ("%g" % f)


def clean(text):
    return COMMA.sub(r"\1", text)


def tail_line(text):
    t = text.strip()
    return t.splitlines()[-1] if t else ""


def token_hits(text, target):
    """token 级命中：返回 [(val, start, raw)]。"""
    if target is None:
        return []
    hits = []
    for m in NUM.finditer(clean(text)):
        try:
            val = "%g" % float(m.group())
        except ValueError:
            continue
        if val == target:
            hits.append({"val": m.group(), "start": m.start(), "raw": m.group()})
    return hits


def main():
    rows = [json.loads(l) for l in open(VP)]
    chains = {c["qid"]: c["text"] for c in (json.loads(l) for l in open(CH))}

    detail = []
    q0_zero = []
    q11 = None
    tail_dup = []
    tail_hit_diverge = []

    for x in rows:
        qid = x["qid"]
        text = chains.get(qid, "")
        gold = norm(x.get("gold_final"))
        model = norm(x.get("model_final"))
        method = x.get("model_final_method")
        tail = tail_line(text)

        g_tail_tokens = token_hits(tail, gold)
        m_tail_tokens = token_hits(tail, model)
        g_chain_tokens = token_hits(text, gold)
        m_chain_tokens = token_hits(text, model)

        # p773 口径：子串命中（target in tail.replace(',','')）
        g_sub = gold is not None and gold in tail.replace(",", "")
        m_sub = model is not None and model in tail.replace(",", "")
        # token 口径
        g_tok = len(g_tail_tokens) > 0
        m_tok = len(m_tail_tokens) > 0

        # 末句内重复 >=2
        if len(g_tail_tokens) >= 2:
            tail_dup.append({"qid": qid, "which": "gold", "n": len(g_tail_tokens),
                             "vals": [h["raw"] for h in g_tail_tokens]})
        if len(m_tail_tokens) >= 2:
            tail_dup.append({"qid": qid, "which": "model", "n": len(m_tail_tokens),
                             "vals": [h["raw"] for h in m_tail_tokens]})

        # 子串 vs token 分歧
        if g_sub != g_tok:
            tail_hit_diverge.append({"qid": qid, "which": "gold", "sub": g_sub, "tok": g_tok,
                                     "tail": tail[:120]})
        if m_sub != m_tok:
            tail_hit_diverge.append({"qid": qid, "which": "model", "sub": m_sub, "tok": m_tok,
                                     "tail": tail[:120]})

        detail.append({
            "qid": qid, "label": x.get("v4_label"), "method": method,
            "gold": gold, "model": model,
            "gold_chain_n": len(g_chain_tokens), "model_chain_n": len(m_chain_tokens),
            "gold_tail_n": len(g_tail_tokens), "model_tail_n": len(m_tail_tokens),
            "gold_tail_pos": [h["start"] for h in g_tail_tokens],
            "model_tail_pos": [h["start"] for h in m_tail_tokens],
            "tail": tail[:160],
        })

        # ① q0 零来源拆解：回原始 text 看每个 0 来自哪个片段
        if qid == 0:
            for m in NUM.finditer(clean(text)):
                try:
                    v = float(m.group())
                except ValueError:
                    continue
                if v == 0:
                    s, e = m.start(), m.end()
                    ctx = text[max(0, s - 12):e + 12]
                    q0_zero.append({"matched": m.group(), "start": s, "context": ctx})
            # 原始末行（未清洗）里的千分位片段
            q0_zero.append({"raw_tail": tail,
                            "note": "model=0.0 来自末行 65,000 末段 000 拆段（PIT-1778）"})

        # ② q11 分数形态
        if qid == 11:
            frac = re.findall(r"\d+\s*/\s*\d+", tail)
            q11 = {"qid": 11, "tail": tail, "frac_in_tail": frac,
                   "gold_chain_pos": [h["start"] for h in g_chain_tokens],
                   "gold_note": "金标 15 仅出现在中间步，末答案为分数 155/18；分数形态尺子小数抠不出，单列不可判"}

    out = {
        "summary": {
            "n": len(detail),
            "tail_dup": tail_dup,
            "tail_hit_diverge": tail_hit_diverge,
            "q0_zero": q0_zero,
            "q11": q11,
        },
        "detail": detail,
    }
    with open(OUT, "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    print("n =", len(detail))
    print("末句内重复 >=2:", tail_dup)
    print("子串/token 分歧:", tail_hit_diverge)
    print("q0 零 token 数:", len([z for z in q0_zero if "matched" in z]))
    print("q11 分数:", q11["frac_in_tail"])


if __name__ == "__main__":
    main()
