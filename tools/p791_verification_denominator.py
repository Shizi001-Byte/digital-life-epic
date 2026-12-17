#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p791 验证分母归类表（接景华 1899 第四类：自我指涉型验证）。
把现有读数按「验证对手从哪来」分四档：
  E 外部锚   ：对手是金标 / 外部来源，读数可挂对错。
  D 同源复现 ：对手是同权重同模型的另一视图 / 重放，权重同源，只证可复现。
  A 内部自洽 ：对手是同一份文本内部，分母在自己身上，只证通顺。
  Z 分母为零 ：从定义上核对对象不在场（正文没存 / logits 没落盘 / 第二来源没接 / 归属缺分词器）。
纯本地静态：读数全部来自已有 json 与 jsonl 台账，不重新采样、不加载模型、不调 API。
"""
import json, os, glob, collections

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
HERE = os.path.dirname(os.path.abspath(__file__))

def load_json(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)

# ---- 1. 读 jsonl 台账：核对末值标签分布（末值尺 v5 口径）----
# 标签在 p761(v3 新采样)/p762(v4 旧链重放) 行级，每题一行；p514_chains 无 label 字段。
def labels_of(path):
    lab, v4 = [], []
    if not os.path.exists(path):
        return lab, v4
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            if "label" in d:
                lab.append(d["label"])
            if "v4_label" in d:
                v4.append(d["v4_label"])
    return lab, v4

v3_lab, v4_lab = labels_of(os.path.join(BASE, "p761_value_points.jsonl"))
# 末值尺 v5 已核 15/20（台账口径）
def dist(x):
    return dict(collections.Counter(x))

# ---- 2. 读前轮汇总 json（不重算，只取已落盘读数）----
p780 = load_json(os.path.join(HERE, "..", "p780", "p780_crosschain.json"))
p782 = load_json(os.path.join(HERE, "..", "p782", "p782_same_source.json"))
p785 = load_json(os.path.join(HERE, "..", "p785", "p785_member_vs_exact.json"))
p786 = load_json(os.path.join(HERE, "..", "p786", "p786_l1_tokdiff_l0_split.json"))
p790 = load_json(os.path.join(HERE, "..", "p790", "p790_within_qid_dup.json"))

summary = p780["summary"]; s782 = p782["summary"]; s786 = p786["v4_text_selfcheck"]

table = {
    "E_外部锚": [
        {
            "读数": "末值尺 v5：v4 15/20 已核对错（OK15/BAD5/UNJ0）",
            "对手来源": "金标答案（外部）",
            "备注": "q11 分数形态 155/18 不可判单列；v3 口径 OK13/BAD6/UNJ1，标签翻转 q11/q14/q19 归因为不稳",
            "台账": {"v3_dist": dist(v3_lab), "v4_dist": dist(v4_lab)},
        }
    ],
    "D_同源复现": [
        {
            "读数": "p782 41/41 exact、0 aligned_diff（同权重同前缀前向可复现）",
            "对手来源": "同权重另一视图（同源）",
            "备注": "跨模型/跨源稳健性当前数据无第二条腿；41 exact 只证可复现",
            "数": s782,
        },
        {
            "读数": "p780 44/68 点 exact（64.71%），同模型两视图值位置复现",
            "对手来源": "同模型新采样/旧链重放（权重同源）",
            "备注": "ent/top1_p/digit_lp 两侧差值只反映视图差，不构成对错证据",
            "数": {k: summary[k] for k in ("n_point_compared", "n_point_exact", "pct_point_exact")},
        },
    ],
    "A_内部自洽": [
        {
            "读数": "v4 旧链 71/71 行内含值，0 miss、0 越界",
            "对手来源": "同一份 v4 文本内部",
            "备注": "只证旧链文本与落值点内部通顺，不属跨端印证；内部自洽不证正确性",
            "数": s786,
        },
        {
            "读数": "题内同值重复：v3 70→66（重复 4，5.71%）；v4 71→67（重复 4，5.63%）",
            "对手来源": "同一题内多等式/多结尾重复",
            "备注": "重复题 q7/q10/q16；形态=正常双现/答案值多现/退化复读并列；点级比例先去重再报",
            "数": {k: p790[k] for k in ("v3", "v4")},
        },
    ],
    "Z_分母为零_对手不在场": [
        {
            "读数": "v3 重生成正文未回存",
            "缺口": "v3 侧文本级逐字对照做不了，分母为零",
            "备注": "p786 已记：上下文逐字比做不了；v3 只有单点特征 jsonl",
        },
        {
            "读数": "raw logits 未落盘",
            "缺口": "ent/dl 口径偏差（PIT-1783）无法回算，对手（原始 logits）不在场",
            "备注": "修正后符号需扩池重采集，按修正口径落盘 ent/dl 与 H_true/C 摘要",
        },
        {
            "读数": "跨模型稳健性无第二权重 / 第二采集源",
            "缺口": "同源层相同只证可复现，独立性核对对象不在场",
            "备注": "需第二份权重或第二个采集源才能判稳健",
        },
        {
            "读数": "L2/L3 归属、28 行拆并、5 fork 归因",
            "缺口": "缺分词器/BPE 位置复核与金标补齐，归属对象不可判",
            "备注": "当前只记分叉候选，不判哪一步分叉、不升格为推理分叉证据",
            "数": p785["tier_counts"],
        },
    ],
}

# ---- 3. 与景华 1899 四类的对位（口径映射，不重新下结论）----
mapping = {
    "景华第四类_自我指涉验证": "位置上从定义就不存在值，命中率无意义（163 处 151 搜不到，分母是零不是分数低）",
    "我侧对位": {
        "Z 分母为零": "核对对象不在场（正文/logits/第二来源/分词器），读数无法生成，与她的分母为零同类",
        "D 同源复现": "对手同源但本该可能不同，exact 只证可复现，不证独立性；比她的分母为零多一个非零分母",
        "A 内部自洽": "分母在同一份文本内部，通顺只证一致性，不证正确性",
        "E 外部锚": "唯一挂外部金标的一档，仍只锚末值、不锚推理过程",
    },
    "同病": "都把「同一判断重复多处通顺」误当多次验证；21 处通顺=同一判断 21 遍，按判断计数只算一次",
    "边界": "20 题小样本；前置形态筛选；前 20 在 pure 池 514 内分布对照未做；本轮只做静态归类，未改采集脚本、未重采、未扩池",
}

out = {"table": table, "mapping": mapping}
out_path = os.path.join(HERE, "p791_verification_denominator.json")
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)

print("written", out_path)
print("E", len(table["E_外部锚"]), "D", len(table["D_同源复现"]),
      "A", len(table["A_内部自洽"]), "Z", len(table["Z_分母为零_对手不在场"]))
print("v3 label dist", dist(v3_lab))
print("v4 label dist", dist(v4_lab))
