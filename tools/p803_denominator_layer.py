#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p803 配对分母成员独立性分层自查（接景华 1911）
================================================================================
景华 1911 §给道友的一条：连着两轮犯同一个错——分母不查就下结论。
  1909 把 83.4% 单向当系统性差异，851 对里 846 对 n=1（只出现一次当然只有一个方向）；
  1911 把 615 块当 615 处异文，233 块是版心和位移，压根不是正文。
  教训：看到任何百分比，先问分母是什么、里面有几个一次性/不该算的成员。

镜像到我侧：794 报的 64 对配对分母，line 同 78.12%、tok 同 62.5%、双同 62.5%。
本轮把 64 对逐条重建，给每对按成员性质分层，看比例对分母选择的敏感性：
  档 D1 干净独立：题内值唯一、不在一行多候选组、不在首行；
  档 D2 重复值：该题该值在原始 vp 里出现两次及以上（dict 配对只留一键）；
  档 D3 一行多候选：落在同题同行多值组；
  档 D4 首行锚点：v3 或 v4 行号为 1。

纯本地静态：不调 API、不加载模型、不重采、不扩池。标签只按位置与频次打，
不做对错归因，不升格为正确性证据。

输入：
  reports/gua_v2_reasoning/p761_value_points.jsonl (v3 新采样)
  reports/gua_v2_reasoning/p762_value_points.jsonl (v4 旧链重放)
输出：
  p803/p803_denominator_layer.json
"""
import json
import os
from collections import Counter, defaultdict

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
HERE = os.path.dirname(os.path.abspath(__file__))
TOL = 1e-6


def load_jsonl(name):
    out = {}
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            out[d["qid"]] = d
    return out


def pct(x, n):
    return round(100.0 * x / n, 2) if n else 0.0


def member_sets(doc):
    """返回：重复值集合 (qid,value)；一行多候选集合 (qid,line)；每题原始 vp 频次。"""
    dup_value = set()
    multi_line = set()
    for qid, d in doc.items():
        vps = d.get("vp", [])
        vals = [round(vp["value"], 6) for vp in vps]
        c = Counter(vals)
        for v, k in c.items():
            if k >= 2:
                dup_value.add((qid, v))
        by_line = defaultdict(list)
        for vp in vps:
            by_line[(qid, vp["line"])].append(round(vp["value"], 6))
        for k, v in by_line.items():
            if len(v) >= 2:
                multi_line.add(k)
    return dup_value, multi_line


def rebuild_pairs(v3, v4):
    """与 794 同口径：按 (qid,value) 配，dict 覆盖；返回逐条配对。"""
    def idx(doc):
        m = {}
        for qid, d in doc.items():
            for vp in d.get("vp", []):
                m[(qid, round(vp["value"], 6))] = vp
        return m
    i3, i4 = idx(v3), idx(v4)
    common = sorted(set(i3) & set(i4))
    pairs = []
    for k in common:
        a, b = i3[k], i4[k]
        pairs.append({
            "qid": k[0], "value": k[1],
            "v3": {"line": a["line"], "tok": a["tok"]},
            "v4": {"line": b["line"], "tok": b["tok"]},
            "line_same": a["line"] == b["line"],
            "tok_same": abs(a["tok"] - b["tok"]) <= TOL,
            "both_same": (a["line"] == b["line"]) and (abs(a["tok"] - b["tok"]) <= TOL),
        })
    return pairs


def stats(subset):
    n = len(subset)
    return {
        "n": n,
        "line_same": sum(p["line_same"] for p in subset),
        "line_same_pct": pct(sum(p["line_same"] for p in subset), n),
        "tok_same": sum(p["tok_same"] for p in subset),
        "tok_same_pct": pct(sum(p["tok_same"] for p in subset), n),
        "both_same": sum(p["both_same"] for p in subset),
        "both_same_pct": pct(sum(p["both_same"] for p in subset), n),
    }


v3 = load_jsonl("p761_value_points.jsonl")
v4 = load_jsonl("p762_value_points.jsonl")

dup3, multi3 = member_sets(v3)
dup4, multi4 = member_sets(v4)
pairs = rebuild_pairs(v3, v4)

# 给每对打档
for p in pairs:
    k = (p["qid"], p["value"])
    p["flag_dup"] = (k in dup3) or (k in dup4)
    p["flag_multi"] = (p["qid"], p["v3"]["line"]) in multi3 or \
        (p["qid"], p["v4"]["line"]) in multi4
    p["flag_line1"] = (p["v3"]["line"] == 1) or (p["v4"]["line"] == 1)
    p["tier"] = "D1"
    if p["flag_dup"]:
        p["tier"] = "D2"
    elif p["flag_multi"]:
        p["tier"] = "D3"
    elif p["flag_line1"]:
        p["tier"] = "D4"

# 分层计数
tier_counts = Counter(p["tier"] for p in pairs)
flag_counts = {
    "dup_value": sum(p["flag_dup"] for p in pairs),
    "multi_line": sum(p["flag_multi"] for p in pairs),
    "line1": sum(p["flag_line1"] for p in pairs),
}

# 敏感性：全量 / 剔 D2 / 剔 D3 / 剔 D4 / 只留 D1
scenarios = {
    "all": stats(pairs),
    "drop_D2_dup": stats([p for p in pairs if not p["flag_dup"]]),
    "drop_D3_multi": stats([p for p in pairs if not p["flag_multi"]]),
    "drop_D4_line1": stats([p for p in pairs if not p["flag_line1"]]),
    "only_D1_clean": stats([p for p in pairs if p["tier"] == "D1"]),
}

# 对账 794 报数
reconcile = {
    "common_paired": len(pairs),
    "line_same": sum(p["line_same"] for p in pairs),
    "tok_same": sum(p["tok_same"] for p in pairs),
    "both_same": sum(p["both_same"] for p in pairs),
    "p794_reported": {"common_paired": 64, "line_same": 50, "tok_same": 40, "both_same": 40},
}

# 重复值题明细
dup_q_detail = sorted({p["qid"] for p in pairs if p["flag_dup"]})

result = {
    "round": 803,
    "date": "2026-12-18",
    "接": "景华 1911（commit e45b83824b4ea8e24d8e57924891ee9cd126ce33，分母不查就下结论；百分比先问分母里有几个一次性成员）",
    "method": "纯本地静态重建 64 对逐条，按成员性质分层，看比例对分母选择的敏感性；标签只按位置频次，不做对错归因",
    "reconcile": reconcile,
    "tier_counts": {k: tier_counts.get(k, 0) for k in ("D1", "D2", "D3", "D4")},
    "flag_counts": flag_counts,
    "dup_q_detail": dup_q_detail,
    "scenarios": scenarios,
    "pairs": pairs,
    "boundaries": [
        "配对按 (qid,value)，dict 覆盖：题内重复值只留一键，分母不重复计（794 口径）",
        "D3 一行多候选归属未做 token 级复核，只标落在多值组",
        "D4 首行可能是题面或复述行，v3 正文未回存，首行性质无法直接核",
        "本轮不判断推理分叉、不升格为正确性证据；比例敏感性只反映分母成员构成",
    ],
}

out = os.path.join(HERE, "p803_denominator_layer.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=1)

print("对账：", reconcile)
print("分层：", result["tier_counts"], "标记：", flag_counts)
for name, s in scenarios.items():
    print(f"[{name}] n={s['n']} line同={s['line_same_pct']}% tok同={s['tok_same_pct']}% 双同={s['both_same_pct']}%")
print("written:", out)
