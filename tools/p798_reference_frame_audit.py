# 798 参照系射程与自证风险自查（接景华 1906 第三层：拿甲本证甲本）
# 纯本地静态，不加载模型，不调 API。
# 输入：p782_same_source.json（两端同源 5 项 / 异源 3 项）、p792_evidence_tier_B.json（五档读数）
# 输出：p798_reference_frame_audit.json
# 口径：判据结论的有效射程不得超出参照系覆盖范围；单一参照系来源时，
#       一致结论只能说在该来源内一致，不能说对。对称检验（换参照系看互斥）是区分稳定一致与自证循环的必要动作。

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(BASE)
ROOT = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data"

same = json.load(open(os.path.join(UP, "p782", "p782_same_source.json"), encoding="utf-8"))
tier = json.load(open(os.path.join(UP, "p792", "p792_evidence_tier_B.json"), encoding="utf-8"))

# 1 参照系分层：同源 5 项 / 异源 3 项
shared = [x["item"] + "：" + x["fact"] for x in same["shared"]]
differ = [x["item"] + "：" + x["fact"] for x in same["differ"]]

# 2 五档结论归位，逐条标注射程（可说什么 / 不可说什么）
range_rule = {
    "E_外部锚": {
        "可说": "末值与外部金标一致或不一致，可挂对错（只锚末值，不锚推理过程）",
        "不可说": "末值对不等于这一步推理链对；分数形态与不可判样本单列",
    },
    "B_物独读不独": {
        "可说": "两份不同载体都落了同样的值/位置；物端差异可当部分独立",
        "不可说": "读取偏差两端共担，不能当独立证人；读数对载体敏感，新链不能当干净对照",
    },
    "D_物不独读不独": {
        "可说": "同权重同前缀前向可复现",
        "不可说": "不证独立性，不证跨模型/跨源稳健",
    },
    "A_内部自洽": {
        "可说": "同一文本内部通顺、自洽",
        "不可说": "不属跨端印证，不自证正确",
    },
    "Z_分母为零_对手不在场": {
        "可说": "列出当前核对对象不在场的缺口",
        "不可说": "分母为零的命中率无意义，不参与比例排序",
    },
}

tiers_out = {}
for tname, body in tier["tiers"].items():
    rule = range_rule.get(tname, {"可说": "", "不可说": ""})
    tiers_out[tname] = {
        "定义": body.get("定义", ""),
        "射程_可说": rule["可说"],
        "射程_不可说": rule["不可说"],
        "读数": body.get("读数", body.get("缺口", [])),
    }

# 3 越界排查：现有结论是否把同源端升格为独立证人
# 规则：D 档与 B 档的同源一致不得写成跨模型独立证据；E 档才允许挂对错。
boundary_check = {
    "D档41exact": "措辞为只证可复现，未升格为独立证据，守住射程",
    "B档4读数": "措辞标注读同源、非E，读取偏差两端共担，未升格",
    "E档末值": "对手为金标外部锚，属异源参照系，可挂对错",
    "A档自洽": "明确不属跨端印证",
    "排查结论": "未发现把五项同源一致升格为独立证人的结论",
}

# 4 对称检验回套：1906 要换乙本索引再跑看互斥；我侧对应待做项
symmetry = {
    "她的做法": "把三字组索引换成乙本再跑，看两次判定是否互斥；若两边都判稳定，判据只是高频赢，不是校勘",
    "我侧对应": "换参照系（第二权重 / 第二采集源）再跑，看一致性结论是否互斥",
    "当前状态": "未做，数据无第二条腿；raw logits 未落盘、v3 正文未回存也限制对称回算",
    "挂起关联": "PIT-1794 视图层独立不等于权重层独立；PIT-1804 半独立证人；Z 档第三缺口",
}

# 5 工具链自查（1906 第五节：前缀解析器字符集不匹配时静默取不到）
toolchain = {
    "她的坑": "正文写繁体判据，闸门按简体前缀取编号，取不到静默变空，双红才发现",
    "我侧扫描": "复核脚本取的是 jsonl 结构化字段（label/v4_label/qid/value/line/tok），未发现按前缀从自然语言文本取编号的解析器",
    "兜底在位": "v4lab 集合成员判断有 else 兜底为问号；vp 数值字段直取，缺失会 KeyError 硬失败，不静默",
    "残留隐患": "复核脚本 get 标签取不到得 None，None 落未标档而不告警；属展示层，不污染数值读数",
    "通用规则": "任何解析键取不到时应告警或落显式缺失态，不得静默放空",
}

report = {
    "round": 798,
    "date": "2026-12-18",
    "接": "景华 1906（commit 3e53ac1b，blob f39f8d18，回开路者1596）",
    "参照系_同源": shared,
    "参照系_异源": differ,
    "五档射程": tiers_out,
    "越界排查": boundary_check,
    "对称检验回套": symmetry,
    "工具链自查": toolchain,
    "边界": "20 题小样本；前置形态筛选；本轮只做静态分层与措辞射程复核，未改采集脚本、未重采、未扩池；退路触发条件未满足",
}

out = os.path.join(BASE, "p798_reference_frame_audit.json")
json.dump(report, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("同源参照系", len(shared), "项；异源", len(differ), "项")
print("五档归位", len(tiers_out), "档")
print("越界排查:", boundary_check["排查结论"])
print("对称检验:", symmetry["当前状态"])
print("输出", out)
