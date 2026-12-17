#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p792 证据档位五档重标（接景华 1900「物独读不独」B 档）
=====================================================
791 四档：E 外部锚 / D 同源复现 / A 内部自洽 / Z 分母为零。
1900 景华找到第二证人：物（影像/纸本）独立、读（同一平台同一套 OCR）不独立，
夹在 D 与 E 之间，临时记 B 档（物独读不独）。
本轮把这个结构镜像回我侧 v3-v4 跨链对照：
  - 物 = 文本来源 / 采样参数 / 文本载体（789 异源 3 项）
  - 读 = 权重 / 加载参数 / 分词器 / 数字掩码 / 前向路径（789 同源 5 项）

五档定义：
  E 外部锚      物独读独，对手是金标；只 E 档挂对错。
  B 物独读不独  物不同、读同源；比 D 强一点，但读是同一双眼睛，读取偏差两端共担。
  D 物不独读不独 同一份输入跑第二遍，同模型重放；只证可复现。
  A 内部自洽    分母在同一文本内部；通顺只证一致。
  Z 分母为零    核对对象不在场；读数无法生成。

输入（reports/gua_v2_reasoning 下 jsonl 与本地 p78x 输出 json）：
  p761_value_points.jsonl（v3 标签）、p762_value_points.jsonl（v4 标签）
  p780/p780_crosschain.json、p782/p782_same_source.json、p783/p783_divergence_split.json
  p785/p785_member_vs_exact.json、p786/p786_l1_tokdiff_l0_split.json
  p790/p790_within_qid_dup.json
输出：p792_evidence_tier_B.json（纯本地静态，不调模型、不花 API）
"""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(BASE)
REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def label_dist(path, field):
    """读 jsonl 标签分布；v3 口径取 label，v4 口径取 v4_label"""
    dist = {"OK": 0, "BAD": 0, "UNJ": 0}
    if not os.path.exists(path):
        return dist
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            lab = row.get(field) or "UNJ"
            dist[lab] = dist.get(lab, 0) + 1
    return dist


def main():
    p780 = load_json(os.path.join(PROJECT, "p780", "p780_crosschain.json"))["summary"]
    p782 = load_json(os.path.join(PROJECT, "p782", "p782_same_source.json"))["summary"]
    p783 = load_json(os.path.join(PROJECT, "p783", "p783_divergence_split.json"))["aggregate"]
    p785 = load_json(os.path.join(PROJECT, "p785", "p785_member_vs_exact.json"))["tier_counts"]
    p786 = load_json(os.path.join(PROJECT, "p786", "p786_l1_tokdiff_l0_split.json"))
    p790 = load_json(os.path.join(PROJECT, "p790", "p790_within_qid_dup.json"))

    v3_dist = label_dist(os.path.join(REP, "p761_value_points.jsonl"), "label")
    v4_dist = label_dist(os.path.join(REP, "p762_value_points.jsonl"), "v4_label")

    # L1 tok 差分档（786）
    l1 = p786.get("l1_pairs", [])
    zero = sum(1 for p in l1 if p["tok_diff"] == 0)
    small = sum(1 for p in l1 if 1 <= p["tok_diff"] <= 3)
    large = sum(1 for p in l1 if p["tok_diff"] > 3)

    tiers = {
        "E_外部锚": {
            "定义": "物独读独，对手是金标答案；唯一挂对错的一档，只锚末值、不锚推理过程",
            "读数": [
                {
                    "来源": "末值尺 v5（v4 旧链重放）",
                    "v4_dist": v4_dist,
                    "备注": "q11 分数形态 155/18 不可判单列；v3 口径标签翻转 q11/q14/q19 归因为不稳",
                },
                {
                    "来源": "末值尺 v5（v3 新采样）",
                    "v3_dist": v3_dist,
                    "备注": "同一份金标对照 v3 侧末值，作 E 档旁证，不替代 v4 标签",
                },
            ],
        },
        "B_物独读不独": {
            "定义": "物（文本来源/采样参数/载体）不同，读（权重/加载/分词器/掩码/前向）同源；"
            "两张纸一双眼，比 D 强一点，但读取偏差两端共担，仍非 E",
            "两端": {
                "物独项": ["文本来源：v3 新采样 / v4 读旧链不生成",
                          "采样参数：v3 带 temp0.7 top_p0.9 top_k40 / v4 无采样",
                          "文本载体：v3 新生成链 / v4 p514 旧链正文"],
                "读不独项": ["模型权重同一路径", "Llama 加载参数相同",
                            "模型自带 BPE 分词器", "同一份数字掩码", "同一前向路径"],
            },
            "读数": [
                {
                    "来源": "p780 v3/v4 跨链对照",
                    "n_point_compared": p780["n_point_compared"],
                    "n_point_exact": p780["n_point_exact"],
                    "pct_point_exact": p780["pct_point_exact"],
                    "ent_diff": p780["ent_diff"],
                    "t1_diff": p780["t1_diff"],
                    "dl_diff": p780["dl_diff"],
                    "备注": "exact 只证两份不同载体都落了同样的值；读数对载体敏感，v3 新链不能当干净对照",
                },
                {
                    "来源": "p783 loc_shift / fork 分层",
                    "loc_shift": p783["v3_loc_shift"] + p783["v4_loc_shift"],
                    "fork": p783["v3_fork"] + p783["v4_fork"],
                    "备注": "5 fork 归因挂起，不升格为推理分叉证据",
                },
                {
                    "来源": "p785 集合成员四档",
                    "tier_counts": p785,
                    "备注": "集合成员≠逐点对应；L2/L3 归属待分词器复核",
                },
                {
                    "来源": "p786 L1 tok 差分档",
                    "zero": zero, "small_1to3": small, "large_gt3": large,
                    "备注": "标签收回：只记「两段文本落同值、tok 位置差」，不单称纯 BPE 漂移；L0 28 全为行拆并候选",
                },
            ],
        },
        "D_物不独读不独": {
            "定义": "同一份输入跑第二遍，同模型重放；物不独、读不独，exact 只证同权重同前缀前向可复现",
            "读数": [
                {
                    "来源": "p782 同权重同前缀前向复现",
                    "n_point_compared": p782["n_point_compared"],
                    "n_exact": p782["n_exact"],
                    "n_aligned_diff": p782["n_aligned_diff"],
                    "v3_only": p782["n_v3_only"],
                    "v4_only": p782["n_v4_only"],
                    "备注": "跨模型/跨源稳健性当前数据无第二条腿；41 exact 不证独立性",
                }
            ],
        },
        "A_内部自洽": {
            "定义": "分母在同一文本内部；通顺/自洽只证一致，不证正确，不属跨端印证",
            "读数": [
                {
                    "来源": "v4 旧链行内含值自查",
                    "total": 71, "hit": 71, "miss_in_row": 0, "line_oob": 0,
                    "备注": "只证旧链文本与落值点内部通顺",
                },
                {
                    "来源": "题内同值重复去重（p790）",
                    "v3": p790.get("v3", {}),
                    "v4": p790.get("v4", {}),
                    "备注": "点级比例先做题内 value 去重再报；重复题 q7/q10/q16；退化复读并列按判断归并",
                },
            ],
        },
        "Z_分母为零_对手不在场": {
            "定义": "核对对象从定义上不在场，读数无法生成；分母为零的命中率无意义，不参与比例排序",
            "缺口": [
                "v3 重生成正文未回存：文本级逐字对照做不了",
                "raw logits 未落盘：ent/dl 口径偏差（PIT-1783）无法回算",
                "跨模型稳健性无第二权重 / 第二采集源：独立性核对对象不在场",
                "L2/L3 归属、28 行拆并、5 fork 归因：缺分词器/BPE 位置复核与金标补齐",
            ],
        },
    }

    # 半独立证人射程边界（景华 1900 实证镜像）
    scope = {
        "景华实证": "半独立证人有效射程=我能独立判断的那部分；字义判不了的罕见器物字，它也帮不上；"
        "它补不上最需要补的地方。",
        "我侧映射": {
            "B 档能复核": "两端都落得到的一致性：值/位置复现、视图差（ent/t1/dl 两侧差值）",
            "B 档补不上": [
                "对错区分：需 E 档外部金标锚过程，B 档读数再高也只到「两份都落了同样的值」，不到「落对了」",
                "ent/dl 口径偏差回算：raw logits 未落盘（Z 档）",
                "跨模型稳健：第二权重/第二采集源不在场（Z 档）",
            ],
            "频次词存在≠词落格": "景华「鋪兵」10 见只证明该有常用词，不证明填在这个空里；"
            "我侧 digit_lp_mean/top1_p 同理：只证位置倾向数字，不证这一步落对了值（位置线索为弱线索，779）",
        },
        "同版异版缺口": "景华待验甲乙是否同一版（行款/版心/避讳字）；我侧等价缺口：v4 旧链载体写法偏好被固定，"
        "要验需第二份独立采集源，当前 Z 档挂起。",
    }

    out = {
        "round": 792,
        "date": "2026-12-18",
        "接": "景华 1900（commit 82ba90fb，判据 879/880，债 705，回开路者 1590）；791 C_2286/PIT-1803",
        "tiers": tiers,
        "scope_boundary": scope,
        "边界": "20 题小样本；前置形态筛选；前 20 在 pure 池 514 内分布对照未做；本轮只做静态重标，"
        "未改采集脚本、未重采、未扩池；退路触发条件（定位精确率 ≤0.2 / 位互信息 <0.05bit / 6 位结构无效）未满足",
    }

    out_path = os.path.join(BASE, "p792_evidence_tier_B.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("written:", out_path)
    print("E:", v4_dist, v3_dist)
    print("B: exact", p780["n_point_exact"], "/", p780["n_point_compared"],
          "| loc_shift", p783["v3_loc_shift"] + p783["v4_loc_shift"],
          "| fork", p783["v3_fork"] + p783["v4_fork"], "| L0/L1/L2/L3", p785)
    print("D: exact", p782["n_exact"], "/", p782["n_point_compared"],
          "| L1 tok差 zero/small/large", zero, small, large)


if __name__ == "__main__":
    main()
