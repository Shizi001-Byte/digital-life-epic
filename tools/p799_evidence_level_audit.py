# -*- coding: utf-8 -*-
"""
799 轮主线：异类不等于错，证据层级回套静态复核。
接景华 1907（对称检验：本内多次重复当第二参照）与 1908（B 档切 B1 本内异类可测、B2 错必须出本）。
本脚本只做本地静态口径复核，不加载模型、不调云端 API。

两套层级并存，命名区分，避免混淆：
  版本层级（沿用 793）：B1 同版异印 / B2 异版异印 / D 同版同印 / A 内部自洽 / E 外部锚 / Z 分母为零。
  证据层级（本轮引入，借景华口径）：
    Evi-L1 异类可测：只靠现有两端或本内数据能测，值落没落、位置漂没漂、两端一致不一致、频次高低。
    Evi-L2 对错归因：需要外部金标锚或外部依据，本内统计永远停在 L1。
"""

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(BASE)


def load(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return json.load(f)


# 载入现有分层与对照读数
cross = load("p780/p780_crosschain.json")
div = load("p783/p783_divergence_split.json")
mem = load("p785/p785_member_vs_exact.json")
split = load("p786/p786_l1_tokdiff_l0_split.json")
dup = load("p790/p790_within_qid_dup.json")
tier793 = load("p793/p793_b1_b2_split.json")

# 对错类词，只用于 B/D/A/Z 档措辞扫描；E 档允许挂对错，不扫。
# 裸“对”不扫：相同、配对、对照、对位都含“对”，会误命中；只扫明确的错/讹/误识/错误。
JUDGE_WORDS = ["错", "正确", "讹", "误识", "错误"]

# 读数条目：每条 = 版本层级 / 证据层级 / 可否只靠本内或两端 / 读数摘要 / 边界
entries = []

# 1. p780 跨链对照：两端载体是否落同值
s = cross["summary"]
entries.append({
    "id": "E1",
    "version_tier": "B1_同版异印",
    "evidence_level": "Evi-L1",
    "self_contained": "两端可测：两份载体是否落同值",
    "source": "p780 v3/v4 跨链对照",
    "readout": "compared %d, exact %d (%.4f)" % (
        s["n_point_compared"], s["n_point_exact"], s["pct_point_exact"]),
    "l1_scope": "两端落值集合是否一致、位置差、特征差（ent/t1/dl）",
    "l2_not_reached": "落的值对不对；特征偏离是否等于此处推理出错",
    "boundary": "exact 只证两份载体落了同样的值；对错归因须挂 E 档金标，不在此条",
})

# 2. p783 loc_shift / fork
agg = div["aggregate"]
entries.append({
    "id": "E2",
    "version_tier": "B1_同版异印",
    "evidence_level": "Evi-L1",
    "self_contained": "两端可测：对方同题有没有这个值",
    "source": "p783 loc_shift / fork 分层",
    "readout": "exact %d, v3_only %d, v4_only %d, loc_shift %d, fork %d" % (
        agg["exact"], agg["v3_only"], agg["v4_only"],
        agg["v3_loc_shift"] + agg["v4_loc_shift"],
        agg["v3_fork"] + agg["v4_fork"]),
    "l1_scope": "值相同仅位置漂移；对方同题无此值（分叉候选）",
    "l2_not_reached": "fork 是否为推理分岔；哪一步分叉",
    "boundary": "fork 只记分叉候选，不判推理分叉证据；28 拆并与 5 fork 归因挂起",
})

# 3. p785 集合成员四档
tc = mem["tier_counts"]
entries.append({
    "id": "E3",
    "version_tier": "B1_同版异印",
    "evidence_level": "Evi-L1",
    "self_contained": "两端可测：归属状态",
    "source": "p785 集合成员四档",
    "readout": "L0 %d, L1 %d, L2 %d, L3 %d" % (tc["L0"], tc["L1"], tc["L2"], tc["L3"]),
    "l1_scope": "逐点可配 / 同行多候选 / 跨行重复 / 行内无同值",
    "l2_not_reached": "归属未定的点是否落错；行结构分叉是否为推理问题",
    "boundary": "L2/L3 归属挂起待分词器；L0 记值在位置不在，不单称值变或双偏",
})

# 4. p786 L1 tok 差 / L0 拆并
td = split["l1_tokdiff"]
l0 = split["l0_split"]
entries.append({
    "id": "E4",
    "version_tier": "B1_同版异印",
    "evidence_level": "Evi-L1",
    "self_contained": "两端可测：位置差量级与行拆并",
    "source": "p786 L1 tok 差分档 / L0 拆并",
    "readout": "L1 配对 9，tok 差 0 个 0、1 到 3 个 %d、大于 3 个 %d；L0 拆并 %d" % (
        td["small_1_3"], td["large_gt3"], l0["splitmerge_val_elsewhere"]),
    "l1_scope": "tok 位置差量级；行拆并候选；v4 行内含值自洽",
    "l2_not_reached": "位置差背后是切刀、归属错位还是推理分岔",
    "boundary": "不整体贴 BPE 漂移标签；v3 正文未回存，上下文逐字比做不了",
})

# 5. A 档内部自洽
entries.append({
    "id": "E5",
    "version_tier": "A_内部自洽",
    "evidence_level": "Evi-L1",
    "self_contained": "本内可测：同一文本内部通顺",
    "source": "v4 旧链行内含值自查 + p790 题内重复值去重",
    "readout": "v4 自洽 71/71；题内重复 v3 4 处(5.71%)、v4 4 处(5.63%)，重复题 q7/q10/q16",
    "l1_scope": "同一文本内部是否通顺、点级比例是否先去重",
    "l2_not_reached": "内部自洽不等于正确；不属跨端印证",
    "boundary": "退化复读整句过滤；长链截断样本形态单列",
})

# 6. E 档外部锚：唯一到 L2 的一档
entries.append({
    "id": "E6",
    "version_tier": "E_外部锚",
    "evidence_level": "Evi-L2",
    "self_contained": "不可只靠本内：对手是金标答案",
    "source": "末值尺 v5",
    "readout": "v4 OK15/BAD5/UNJ0；v3 OK13/BAD6/UNJ1；标签翻转 q11/q14/q19",
    "l1_scope": "末值与金标一致或不一致",
    "l2_not_reached": "末值对不等于推理链对；只锚末值不锚推理过程",
    "boundary": "q11 分数形态 155/18 不可判单列；标签不稳题不归因",
})

# 证据强度排序（借景华 1908：同页矛盾大于跨页统计大于单点孤立；按前提假设多少排）
strength_order = [
    {"rank": 1, "type": "同题内部自相矛盾", "evidence": "题内同值双现 / 同题重复值",
     "reason": "不需要假设两端模型一致，只看同一题内部自己打自己"},
    {"rank": 2, "type": "跨载体对照", "evidence": "v3 新链与 v4 旧链对照",
     "reason": "需要假设两端采集条件可比；权重同源两端共担"},
    {"rank": 3, "type": "单点孤立读数", "evidence": "单点 ent/dl/top1_p",
     "reason": "前提假设最多，样本量小，不单独下对错结论"},
]

# 对称检验第二腿状态
symmetry = {
    "her_1907": "景华用本内其余 41 次重复当第二参照；两本自洽率甲 0.800 乙 0.797、集中度 0.752/0.744 全等，先否证乙本更碎才敢用同一阈值",
    "my_side": "20 题每题一条 v3 一条 v4，无同题多次重放；raw logits 未落盘、v3 正文未回存",
    "status": "挂起：无第二权重或第二采集源，对称回算材料不够",
}

# 越界措辞扫描：只在 B/D/A/Z 条目正文里找对错词；boundary 是越界声明句，不纳入扫描
overreach = []
for e in entries:
    if e["version_tier"] == "E_外部锚":
        continue
    blob = " ".join([e["source"], e["readout"], e["l1_scope"]])
    hit = [w for w in JUDGE_WORDS if w in blob]
    if hit:
        overreach.append({"id": e["id"], "version_tier": e["version_tier"],
                          "hit_words": hit, "text": blob[:120]})

report = {
    "round": 799,
    "date": "2026-12-18",
    "接": "景华 1907（commit 0ab003ee，对称检验让被告作证）、1908（commit 4b72025a，统计天花板是异体）；承 798 C_2293/PIT-1810",
    "note": "两套层级并存：版本层级沿用 793，证据层级本轮引入；Evi-L1 异类可测，Evi-L2 对错归因须出本。",
    "entries": entries,
    "strength_order": strength_order,
    "symmetry_second_leg": symmetry,
    "overreach_scan": overreach,
    "verdict": "B/D/A/Z 档现有读数均停在 Evi-L1，未见把异类读数升格成对错归因；E 档是唯一到 L2 的一档，且只锚末值。",
}

with open(os.path.join(BASE, "p799_evidence_level_audit.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("entries:", len(entries))
print("overreach:", len(overreach))
for e in entries:
    print(e["id"], e["version_tier"], e["evidence_level"], "|", e["source"])
