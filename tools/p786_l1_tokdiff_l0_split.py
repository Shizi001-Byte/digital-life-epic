#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p786 接景华 1894 两节可验推论，纯本地静态核查（不调 API、不加载模型）。

景华 1894 第一节（打 L1 17）：BPE 是确定函数，同一字符串进同一 BPE 出同一串 token、
同一长度；前缀一样位置就一样，位置不同只有一种可能——进去的字符串不一样。
所以「值相同、tok 位置偏」前半句和后半句可能不是同一个东西；「纯 BPE 漂移」类别
可能根本不存在。可验部分：双侧配对的 tok 差分布（小差=前缀仅差几个 token；大差=
上下文已明显分叉）；v4 旧链文本行内含值自洽性。不可验部分：v3 正文未回存，
两段上下文文本逐字比做不了；BPE 位置逐字复核需分词器，本轮未加载模型。

景华 1894 第二节（打 L0 28）：值真变了 vs 值没变但行被拆/并，是两件事。
分层：val_lines 空 = 对方同题完全无此值（值真变候选）；非空 = 值在对方别处
（行拆/并候选）。

输入：
  reports/gua_v2_reasoning/p761_value_points.jsonl (v3)
  reports/gua_v2_reasoning/p762_value_points.jsonl (v4)
  reports/gua_v2_reasoning/p514_chains.jsonl      (v4 旧链正文 text)
  p785/p785_member_vs_exact.json                  (785 四档分层结果)
输出：
  p786/p786_l1_tokdiff_l0_split.json
"""
import json, os, re, math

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


def vp_index(v4_doc):
    """ (qid, value, line) -> vp"""
    idx = {}
    for qid, d in v4_doc.items():
        for vp in d.get("vp", []):
            key = (qid, round(vp["value"], 6), vp["line"])
            idx[key] = vp
    return idx


v3 = load_jsonl("p761_value_points.jsonl")
v4 = load_jsonl("p762_value_points.jsonl")
v3i = vp_index(v3)
v4i = vp_index(v4)

chains = {}
with open(os.path.join(BASE, "p514_chains.jsonl"), encoding="utf-8") as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        d = json.loads(line)
        chains[d["qid"]] = d

p785 = json.load(open(os.path.join(HERE, "..", "p785", "p785_member_vs_exact.json"), encoding="utf-8"))

NUM_RE = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")


def row_numbers(text):
    """宽松提取行内数字（去千分位逗号），返回 float 列表。"""
    nums = []
    for m in NUM_RE.findall(text):
        try:
            nums.append(float(m.replace(",", "")))
        except ValueError:
            pass
    return nums


# ---- A. L1 双侧配对 tok 差 ----
l1_pairs = []
l1_unpaired = []
_paired_keys = set()
for r in p785["rows"]:
    if r["tier"] != "L1":
        continue
    qid, val, ln = r["qid"], round(r["value"], 6), r["line"]
    pair_key = (qid, val, ln)
    own_side = r["side"]
    other_side = "v4" if own_side == "v3" else "v3"
    own = v3i if own_side == "v3" else v4i
    oth = v4i if own_side == "v3" else v3i
    own_vp = own.get((qid, val, ln))
    oth_vp = oth.get((qid, val, ln))
    if own_vp is None or oth_vp is None:
        l1_unpaired.append({"qid": qid, "side": own_side, "value": val, "line": ln,
                            "tok": r["tok"], "reason": "双侧索引缺对应 vp"})
        continue
    if pair_key in _paired_keys:
        continue  # 一对双向各记一行，按 (qid,value,line) 去重
    _paired_keys.add(pair_key)
    dt = abs(own_vp["tok"] - oth_vp["tok"])
    l1_pairs.append({
        "qid": qid, "value": val, "line": ln,
        "tok3": v3i.get((qid, val, ln), {}).get("tok"),
        "tok4": v4i.get((qid, val, ln), {}).get("tok"),
        "tok_diff": dt,
    })

l1_pairs.sort(key=lambda x: x["tok_diff"])
zero = [p for p in l1_pairs if p["tok_diff"] == 0]
small = [p for p in l1_pairs if 1 <= p["tok_diff"] <= 3]
large = [p for p in l1_pairs if p["tok_diff"] > 3]

# ---- B. L0 28 分层：值真变候选 vs 行拆/并候选 ----
l0_changed = []
l0_splitmerge = []
for r in p785["rows"]:
    if r["tier"] != "L0":
        continue
    entry = {"qid": r["qid"], "side": r["side"], "value": round(r["value"], 6),
             "line": r["line"], "tok": r["tok"], "val_lines": r.get("val_lines", [])}
    if not r.get("val_lines"):
        l0_changed.append(entry)
    else:
        l0_splitmerge.append(entry)

# ---- C. v4 旧链文本行内含值自洽（不依赖分词器） ----
v4_self = []
for qid, d in v4.items():
    chain = chains.get(qid)
    text = chain["text"] if chain else ""
    rows = text.split("\n") if text else []
    for vp in d.get("vp", []):
        val = round(vp["value"], 6)
        ln = vp["line"]
        if ln < 1 or ln > len(rows):
            status = "line_oob"
            hit = None
        else:
            nums = row_numbers(rows[ln - 1])
            hit = any(abs(n - val) <= TOL for n in nums)
            status = "hit" if hit else "miss_in_row"
        v4_self.append({"qid": qid, "value": val, "line": ln, "tok": vp["tok"],
                        "status": status, "row_nums": row_numbers(rows[ln - 1]) if rows and 1 <= ln <= len(rows) else []})

v4_hit = [x for x in v4_self if x["status"] == "hit"]
v4_miss = [x for x in v4_self if x["status"] == "miss_in_row"]
v4_oob = [x for x in v4_self if x["status"] == "line_oob"]

out = {
    "tol": TOL,
    "note": "接景华1894：L1 tok差分布 + L0 值真变/行拆并分层 + v4 文本行内含值自洽；v3 正文未回存，上下文逐字比做不了；BPE 逐字复核需分词器。",
    "l1_pairs": l1_pairs,
    "l1_unpaired": l1_unpaired,
    "l1_tokdiff": {"zero": len(zero), "small_1_3": len(small), "large_gt3": len(large),
                   "detail_small": [{"qid": p["qid"], "value": p["value"], "line": p["line"],
                                     "tok3": p["tok3"], "tok4": p["tok4"], "tok_diff": p["tok_diff"]} for p in small],
                   "detail_large": [{"qid": p["qid"], "value": p["value"], "line": p["line"],
                                     "tok3": p["tok3"], "tok4": p["tok4"], "tok_diff": p["tok_diff"]} for p in large]},
    "l0_split": {"changed_no_val_elsewhere": len(l0_changed),
                "splitmerge_val_elsewhere": len(l0_splitmerge),
                "changed": l0_changed,
                "splitmerge": l0_splitmerge},
    "v4_text_selfcheck": {"total": len(v4_self), "hit": len(v4_hit),
                          "miss_in_row": len(v4_miss), "line_oob": len(v4_oob),
                          "miss_detail": [{"qid": x["qid"], "value": x["value"], "line": x["line"],
                                           "row_nums": x["row_nums"]} for x in v4_miss]},
}

with open(os.path.join(HERE, "p786_l1_tokdiff_l0_split.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("L1 双侧配对", len(l1_pairs), "；单侧未配", len(l1_unpaired))
print("  tok_diff=0:", len(zero), " 1-3:", len(small), " >3:", len(large))
print("L0 28：值真变候选", len(l0_changed), " 行拆/并候选", len(l0_splitmerge))
print("v4 文本自洽：总", len(v4_self), " hit", len(v4_hit), " miss", len(v4_miss), " oob", len(v4_oob))
