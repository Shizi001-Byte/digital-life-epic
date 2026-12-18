# -*- coding: utf-8 -*-
# p804 三套分层口径交叉对账（纯本地静态，不调 API、不加载模型）
# 对照三方：
#   803 配对口径（64 对，两端值集交集去重）：D2 dup_value / D3 multi_line / D4 line1
#   794 锚点重复度（vp 口径，v3 70 / v4 71）：multi_vp_per_line / q_dup_detail / line1
#   790 题内重复值（vp 口径，per_q raw/dedup/dup）：union_dup_q
# 目标：核查标签是否自洽、成员是否重合、粒度差在哪，不做对错归因。
import json, collections, os

BASE = "/home/user/Doubao/chats/38439031943973378"
rep = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

def load_jsonl(fn):
    out = []
    for line in open(fn):
        line = line.strip()
        if line:
            out.append(json.loads(line))
    return out

v3_rows = load_jsonl(os.path.join(rep, "p761_value_points.jsonl"))
v4_rows = load_jsonl(os.path.join(rep, "p762_value_points.jsonl"))

# 原始 jsonl：每题每行 vp 列表
def per_q_line(rows):
    out = {}
    for r in rows:
        lines = collections.defaultdict(list)
        for vp in r["vp"]:
            lines[vp["line"]].append(vp["value"])
        out[r["qid"]] = {l: v for l, v in lines.items()}
    return out

a3 = per_q_line(v3_rows)
a4 = per_q_line(v4_rows)

# 每题一行多候选（任一行 >=2 vp）
def multi_q(amap):
    return {q for q, lines in amap.items() if any(len(v) >= 2 for v in lines.values())}

m3, m4 = multi_q(a3), multi_q(a4)

# 794 / 790 存档读数
j794 = json.load(open(os.path.join(BASE, "p794/p794_anchor_repeat_audit.json")))
j790 = json.load(open(os.path.join(BASE, "p790/p790_within_qid_dup.json")))
j803 = json.load(open(os.path.join(BASE, "p803/p803_denominator_layer.json")))

pairs = j803["pairs"]

# 803 按题聚合
byq = collections.defaultdict(list)
for p in pairs:
    byq[p["qid"]].append(p)

dup_q_803 = sorted({p["qid"] for p in pairs if p["flag_dup"]})
multi_q_803 = sorted({p["qid"] for p in pairs if p["flag_multi"]})
line1_q_803 = sorted({p["qid"] for p in pairs if p["flag_line1"]})

# 794 重复值 q
dup_q_794 = sorted({int(q) for q in j794["v3"]["within_q_dup_value"]["q_dup_detail"].keys()})
# 794 multi 组 q
multi_q_794_v3 = sorted({g["qid"] for g in j794["v3"]["multi_vp_per_line"]["groups_detail"]})
multi_q_794_v4 = sorted({g["qid"] for g in j794["v4"]["multi_vp_per_line"]["groups_detail"]})
# 790 重复值 q
dup_q_790 = sorted(j790["union_dup_q"])

# 叠加矩阵（按配对计）
def pair_flags(p):
    return (p["flag_dup"], p["flag_multi"], p["flag_line1"])

overlap = collections.Counter()
for p in pairs:
    overlap[pair_flags(p)] += 1

# 每题叠加明细
q_overlap = {}
for q, ps in byq.items():
    q_overlap[q] = {
        "n_pair": len(ps),
        "dup": any(x["flag_dup"] for x in ps),
        "multi": any(x["flag_multi"] for x in ps),
        "line1": any(x["flag_line1"] for x in ps),
        "values": [x["value"] for x in ps],
    }

# 零 vp 题：原始 jsonl 里两端解析出 0 个落值点的题
paired_q = sorted(byq.keys())
all_q = sorted({r["qid"] for r in v3_rows})
unpaired_q = sorted(set(all_q) - set(paired_q))

# 粒度对照：每题 v3 raw/dedup、v4 raw/dedup、配对交集值数
v3_perq = {x["qid"]: x for x in j790["v3"]["per_q"]}
v4_perq = {x["qid"]: x for x in j790["v4"]["per_q"]}
gran = {}
for q in all_q:
    a, c = v3_perq.get(q, {}), v4_perq.get(q, {})
    gran[q] = {
        "v3_raw": a.get("raw"), "v3_dedup": a.get("dedup"),
        "v4_raw": c.get("raw"), "v4_dedup": c.get("dedup"),
        "n_pair": len(byq.get(q, [])),
        "paired": q in byq,
    }

result = {
    "round": 804,
    "date": "2026-12-18",
    "method": "纯本地静态交叉对账；803 配对口径 vs 794/790 vp 口径；只核标签自洽与成员重合，不做对错归因",
    "reconcile": {
        "n_pairs": len(pairs),
        "n_paired_q": len(paired_q),
        "all_q": len(all_q),
        "zero_vp_q": unpaired_q,
        "zero_vp_note": "q8/q11 两端 n_vp=0，正则未解析出落值点（q8 末值 230 对、q11 分数形态不可判），属解析缺口，非值集无交集",
    },
    "dup_crosscheck": {
        "D2_dup_q_803": dup_q_803,
        "dup_q_794": dup_q_794,
        "dup_q_790": dup_q_790,
        "three_way_match": dup_q_803 == dup_q_794 == dup_q_790,
    },
    "multi_crosscheck": {
        "D3_multi_q_803": multi_q_803,
        "multi_q_794_v3": multi_q_794_v3,
        "multi_q_794_v4": multi_q_794_v4,
        "multi_q_raw_v3": sorted(m3),
        "multi_q_raw_v4": sorted(m4),
        "union_match": multi_q_803 == sorted(m3 | m4),
        "note": "803 按任一端并集标 multi；q14 仅 v3 一行多候选、v4 无",
    },
    "line1_crosscheck": {
        "D4_line1_q_803": line1_q_803,
        "v3_line1_vp": j794["v3"]["line"]["line_1_vp"],
        "v4_line1_vp": j794["v4"]["line"]["line_1_vp"],
        "note": "803 按配对对（任一端 line=1）；794 按单端 vp 计数，跨端粒度不同不可直接比",
    },
    "overlap_pairs": {str(k): v for k, v in overlap.items()},
    "q_overlap": q_overlap,
    "granularity": gran,
    "boundaries": [
        "重复值三题三套口径完全重合；multi 三题与原始 jsonl 两端并集一致；标签自洽",
        "粒度差：803 是配对交集口径（一题一值一键），794/790 是单端 vp 口径；vp 数与配对数不可直接互比",
        "64 对分母是 18 题；另 q8/q11 两端解析出 0 个落值点（正则漏采/分数形态），属解析缺口，不属配对缺口，归 777/1763 挂起",
        "配对交集天然偏向少的一端，多出的 vp 进不了配对账，属集合成员问题（785/797 挂起），本轮不另下结论",
        "选择效应与归属风险仍挂起待分词器复核；本轮不做对错归因",
    ],
}

out = os.path.join(BASE, "p804/p804_crosscaliber.json")
json.dump(result, open(out, "w"), ensure_ascii=False, indent=2)

# 打印关键结论
print("n_pairs", len(pairs), "paired_q", len(paired_q), "zero_vp", unpaired_q)
print("dup three-way match:", result["dup_crosscheck"]["three_way_match"])
print("multi union match:", result["multi_crosscheck"]["union_match"])
print("multi 803", multi_q_803, "raw v3", sorted(m3), "raw v4", sorted(m4))
print("overlap (dup,multi,line1)->n:", dict(overlap))
print("written", out)
