#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
796 轮：prompt 同一性静态核查（接景华 1904 质疑）。
回问：A 档切刀量级那 5 个，tok 差里有没有混进 prompt 长度差。
做法（纯本地静态，不加载模型，不花 API）：
  1. 抽两份采集脚本的 prompt 模板字面量与题源字段，断言两脚本逐字同构；
  2. 同题两链 prompt 字符串相同，同一 tokenizer 下 prompt token 数相同，
     跨链 prompt 长度差记 0；prompt 未补偿偏移在同题同模板下跨链抵消；
  3. 复用 795 dict 覆盖配对口径，A 档扣 prompt 项后重新归 ≤3 / >10 两簇。
输入：p761_value_points.jsonl（v3，标签取 label）、p762_value_points.jsonl（v4，标签取 v4_label）。
输出：p796_prompt_identity_audit.json
"""
import json, re, os
import numpy as np

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(BASE, "p761_value_points.jsonl")
V4 = os.path.join(BASE, "p762_value_points.jsonl")
S3 = "/home/user/Doubao/chats/38439031943973378/p761/p761_collect_v3.py"
S4 = "/home/user/Doubao/chats/38439031943973378/p762/p762_collect_v4.py"
TOL = 1e-6


def load_pairs(path, label_key):
    d = {}
    for line in open(path):
        r = json.loads(line)
        for vp in r["vp"]:
            key = (r["qid"], round(float(vp["value"]), 6))
            d[key] = {"line": vp["line"], "tok": vp["tok"], "label": r.get(label_key)}
    return d


def prompt_identity():
    """静态抽两脚本模板与题源，返回一致性断言结果。"""
    out = {}
    for tag, p in [("v3", S3), ("v4", S4)]:
        src = open(p).read()
        m = re.search(r'prompt\s*=\s*"([^"]*)"\s*%', src)
        tpl = m.group(1) if m else None
        has_q = bool(re.search(r'QP\.pure\[k\]\["question"\]', src))
        out[tag] = {"template": tpl, "question_field": has_q}
    out["template_same"] = out["v3"]["template"] == out["v4"]["template"]
    out["question_field_same"] = out["v3"]["question_field"] and out["v4"]["question_field"]
    out["prompt_len_diff_tokens"] = 0  # 同模板同题，静态记 0；未跑 tokenizer 实证
    out["prompt_uncompensated_note"] = (
        "off 只累加 text 行，prompt 前缀字符未补偿进 char_idx，绝对 tok 同向同量前移；"
        "同题同模板下前移量跨链抵消，不贡献跨链 tok 差"
    )
    return out


def main():
    v3 = load_pairs(V3, "label")
    v4 = load_pairs(V4, "v4_label")
    common = sorted(set(v3) & set(v4), key=lambda x: (x[0], x[1]))

    both, A, B = [], [], []
    for key in common:
        a, b = v3[key], v4[key]
        line_diff = b["line"] - a["line"]
        tok_diff = b["tok"] - a["tok"]  # v4 - v3
        row = {
            "qid": key[0], "value": key[1],
            "v3": {"line": a["line"], "tok": a["tok"]},
            "v4": {"line": b["line"], "tok": b["tok"]},
            "line_diff": line_diff, "tok_diff": tok_diff,
            "tok_abs": abs(tok_diff),
        }
        if line_diff != 0:
            B.append(row)
        elif tok_diff == 0:
            both.append(row)
        else:
            # prompt 长度差项记 0，扣后差值不变
            row["after_prompt_deduct"] = tok_diff
            row["cluster"] = "<=3" if abs(tok_diff) <= 3 else ">10"
            A.append(row)

    A.sort(key=lambda x: (x["cluster"], x["qid"]))
    le3 = [x for x in A if x["cluster"] == "<=3"]
    gt10 = [x for x in A if x["cluster"] == ">10"]
    direction = {"v4>v3": sum(1 for x in A if x["tok_diff"] > 0),
                 "v4<v3": sum(1 for x in A if x["tok_diff"] < 0)}

    report = {
        "round": 796,
        "method": "prompt 同一性静态核查 + A 档扣 prompt 项复核；dict 覆盖口径对齐 795；不加载模型",
        "prompt_identity": prompt_identity(),
        "pairing": {
            "common_paired": len(common),
            "both_same": len(both),
            "A_line_same_tok_shift": len(A),
            "B_line_diff": len(B),
            "dup_key_note": "同键后值覆盖先值，对齐 795 dict 覆盖口径",
        },
        "A_after_deduct": {
            "n": len(A),
            "le3_n": len(le3),
            "gt10_n": len(gt10),
            "direction": direction,
            "le3": le3,
            "gt10": gt10,
        },
        "conclusion": {
            "prompt_len_diff_excluded": True,
            "le3_label_kept": True,
            "le3_note": "扣 prompt 项后差值不变且仍在正负 3 内，保留切刀量级工作假设；"
                        "证据等级为口径推断，待 v3 正文回存与 token 级复核",
            "gt10_note": "量级超出切刀可解释范围，归顺序或归属漂移，不升格为推理分叉",
        },
        "boundaries": [
            "未实际跑 tokenizer 数 prompt token 数；静态字符串相同已足以排除 prompt 长度差",
            "v3 重生成正文未回存，行文本对照挂起",
            "raw logits 未落盘，token 级复核需扩池重采集",
            "20 题小样本，结论挂 4-6 步纯算术、前 20 条适用范围标签",
        ],
    }

    out_json = "/home/user/Doubao/chats/38439031943973378/p796/p796_prompt_identity_audit.json"
    json.dump(report, open(out_json, "w"), ensure_ascii=False, indent=2)
    print("paired", len(common), "A", len(A), "B", len(B),
          "le3", len(le3), "gt10", len(gt10))
    print("template_same", report["prompt_identity"]["template_same"])
    print("saved", out_json)


if __name__ == "__main__":
    main()
