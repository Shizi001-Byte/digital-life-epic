#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p794 锚点重复度自查（接景华 1902，commit 2ea20687fcc4c77ebe99f59992798d488d6b2a28）
================================================================================
景华 1902 §三 两次翻车：
  第一次：页首 8–10 字 find 到对方全文，假共页——页尾「一凡」、段首「洪武二十六年
          定」全书反复出现，find 永远命中第一处；
  第二次：加单调约束，一次早错把指针拖前头，后面全 miss。
  拐点：不比页首比全文，整章折异体后 difflib，只看「你那边有、我这边没有」且
        净增 ≥40 字的块；净增为 0 才是无字铁证。
镜像到我侧：用 line（换行切步）/ tok（BPE 位置）做步界对位锚点时，锚点本身会
重复——高频前缀（每步同一格式头开）会让对位全撞开头；要么反向查「这段值/串只在
你那边有」，要么锚点取长度足够的长串。

本轮纯本地静态自查：不调 API、不加载模型、不重采、不扩池。只量化锚点重复/归属
风险敞口，不给对错归因。

输入：
  reports/gua_v2_reasoning/p761_value_points.jsonl (v3 新采样)
  reports/gua_v2_reasoning/p762_value_points.jsonl (v4 旧链重放)
输出：
  p794/p794_anchor_repeat_audit.json

口径待验（挂起，不在本轮下结论）：
  - tok 是行内位置还是全局 BPE 位置，vp 字段未标注；需分词器复核（raw logits 未落盘）。
  - v3 正文未回存，锚点对应的文本前缀是否高频重复，无法直接核。
  - 一行多等式的归属（同一 line 上多个值挂哪一步）未做 token 级复核。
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


def summarize(vdoc, tag):
    n_vp = 0
    line_hist = Counter()
    # 一行多 vp：(qid, line) -> [value]
    by_line = defaultdict(list)
    # 题内重复 value
    qid_values = defaultdict(list)
    tok_all = []
    tok_min_per_q = {}

    for qid, d in vdoc.items():
        vps = d.get("vp", [])
        tok_min_per_q[qid] = min((vp["tok"] for vp in vps), default=None)
        for vp in vps:
            n_vp += 1
            line = vp["line"]
            tok = vp["tok"]
            line_hist[line] += 1
            by_line[(qid, line)].append(round(vp["value"], 6))
            qid_values[qid].append(round(vp["value"], 6))
            tok_all.append(tok)

    # 一行多 vp 的组
    multi_line_groups = [
        {"qid": k[0], "line": k[1], "n": len(v), "values": v}
        for k, v in by_line.items() if len(v) >= 2
    ]
    n_multi_vp = sum(g["n"] for g in multi_line_groups)
    q_with_multi = len({g["qid"] for g in multi_line_groups})

    # 题内重复 value
    dup_value_vp = 0
    q_dup = {}
    dedup_total = 0
    for qid, vals in qid_values.items():
        c = Counter(vals)
        dup = {v: k for v, k in c.items() if k >= 2}
        if dup:
            q_dup[qid] = dup
            dup_value_vp += sum(k for k in dup.values())
        dedup_total += len(c)

    # tok 分布（口径待验）
    tok_sorted = sorted(tok_all)
    def q(qf):
        if not tok_sorted:
            return None
        return tok_sorted[min(len(tok_sorted) - 1, int(qf * (len(tok_sorted) - 1)))]

    summary = {
        "tag": tag,
        "n_q": len(vdoc),
        "n_vp": n_vp,
        "line": {
            "line_histogram": dict(sorted(line_hist.items())),
            "line_1_vp": line_hist.get(1, 0),
            "line_1_pct": pct(line_hist.get(1, 0), n_vp),
            "distinct_line": len(line_hist),
        },
        "multi_vp_per_line": {
            "groups": len(multi_line_groups),
            "vp_in_multi_group": n_multi_vp,
            "vp_in_multi_group_pct": pct(n_multi_vp, n_vp),
            "q_with_multi_group": q_with_multi,
            "groups_detail": sorted(multi_line_groups, key=lambda g: (g["qid"], g["line"])),
        },
        "within_q_dup_value": {
            "note": "复核 PIT-1802 口径，只列重复，不重下比例结论",
            "q_with_dup": len(q_dup),
            "vp_in_dup_value": dup_value_vp,
            "dedup_vp_total": dedup_total,
            "raw_vp_total": n_vp,
            "q_dup_detail": q_dup,
        },
        "tok_position": {
            "note": "tok 行内/全局口径未标注，待分词器复核；仅报分布",
            "min": tok_sorted[0] if tok_sorted else None,
            "p25": q(0.25),
            "median": q(0.5),
            "p75": q(0.75),
            "max": tok_sorted[-1] if tok_sorted else None,
            "tok_le_3": sum(1 for t in tok_all if t <= 3),
            "tok_le_3_pct": pct(sum(1 for t in tok_all if t <= 3), n_vp),
            "tok_min_per_q": tok_min_per_q,
        },
    }
    return summary


def cross_pair(v3, v4):
    """按 (qid, value) 配对，比 line/tok 一致（B1 内部锚点载体稳定性）。"""
    def idx(doc):
        m = {}
        for qid, d in doc.items():
            for vp in d.get("vp", []):
                m[(qid, round(vp["value"], 6))] = vp
        return m
    i3, i4 = idx(v3), idx(v4)
    common = sorted(set(i3) & set(i4))
    line_same = tok_same = both_same = 0
    detail = []
    for k in common:
        a, b = i3[k], i4[k]
        ls = a["line"] == b["line"]
        ts = abs(a["tok"] - b["tok"]) <= TOL
        line_same += ls
        tok_same += ts
        both_same += (ls and ts)
        if not (ls and ts):
            detail.append({"qid": k[0], "value": k[1],
                           "v3": {"line": a["line"], "tok": a["tok"]},
                           "v4": {"line": b["line"], "tok": b["tok"]},
                           "line_same": ls, "tok_same": ts})
    return {
        "common_paired": len(common),
        "line_same": line_same,
        "line_same_pct": pct(line_same, len(common)),
        "tok_same": tok_same,
        "tok_same_pct": pct(tok_same, len(common)),
        "both_same": both_same,
        "both_same_pct": pct(both_same, len(common)),
        "mismatch_detail": detail,
    }


v3 = load_jsonl("p761_value_points.jsonl")
v4 = load_jsonl("p762_value_points.jsonl")

result = {
    "round": 794,
    "date": "2026-12-18",
    "接": "景华 1902（commit 2ea20687fcc4c77ebe99f59992798d488d6b2a28，六页差无一页正文；锚点本身会重复；净增为 0 才是无字铁证；页界定同版定不了叶数）",
    "method": "纯本地静态自查，不调 API、不加载模型、不重采、不扩池；只量化锚点重复/归属风险敞口，不给对错归因",
    "v3": summarize(v3, "v3 新采样"),
    "v4": summarize(v4, "v4 旧链重放"),
    "cross_pair_v3_v4": cross_pair(v3, v4),
    "boundaries": [
        "tok 行内/全局口径未标注，待分词器复核（raw logits 未落盘，PIT-1783）",
        "v3 正文未回存，锚点文本前缀是否高频重复无法直接核",
        "一行多等式归属未做 token 级复核；28 行拆并 + 5 fork 归因挂起",
        "本轮不判断推理分叉、不升格为正确性证据",
    ],
}

out = os.path.join(HERE, "p794_anchor_repeat_audit.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=1)

# 终端摘要
for side in ("v3", "v4"):
    s = result[side]
    m = s["multi_vp_per_line"]
    d = s["within_q_dup_value"]
    t = s["tok_position"]
    print(f"[{side}] vp={s['n_vp']} 一行多vp组={m['groups']} 占{m['vp_in_multi_group_pct']}% "
          f"重复value vp={d['vp_in_dup_value']} 去重后={d['dedup_vp_total']} "
          f"line1占比={s['line']['line_1_pct']}% tok≤3={t['tok_le_3_pct']}%")
c = result["cross_pair_v3_v4"]
print(f"[cross] 配对={c['common_paired']} line同={c['line_same_pct']}% "
      f"tok同={c['tok_same_pct']}% 双同={c['both_same_pct']}%")
print("written:", out)
