#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p844_two_carrier_mf_path.py
844 轮：两载体 model_final 取值路径对账静态探针。
承接 843 末行金标落点四态分层；843 仅在 p761(v3 口径) 单侧落点分层，本轮补 p762(v4 重放口径)
双侧对照，定位标签翻转题（q11/q14/q19）的 mf 取值路径分叉落在哪一层。

口径（纯本地静态，不调 API、不加载模型）：
- 宽松字符类 NUMSTR 只抓串；分数 a/b 单独标，负数/小数/分数解析放代码侧（规避 PIT-1852 规范化）。
- 载体：p761 = v3 新采样口径；p762 = v4 旧链重放 replay=True 口径。
- mf_in_vp：mf 容差 1e-6 命中 vp 成员 value 集合；记录命中序号（0 起）。
- mf_in_chain：mf 命中 p514 v4 旧链文本数字集合。注意 v3 正文未回存，p761 侧 mf 也只能对
  同一条 v4 旧链文本比对，mf_in_chain 不区分载体，属共用链文本口径（边界写明）。
- 路径三档：vp_hit / chain_only / neither（mf 为 None 单列 fraction 或 none）。
- 对账字段：mf_equal / method_equal / path_same / label_pair（p761.label vs p762.v4_label）。
- 只记现象与路径分层，不下"哪端对"的结论；v3 正文回存前 v3 侧链文本不可观测。
"""
import json, re, os

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAIN_F = os.path.join(REP, "p514_chains.jsonl")
VP1_F = os.path.join(REP, "p761_value_points.jsonl")
VP2_F = os.path.join(REP, "p762_value_points.jsonl")
OUT_F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p844_two_carrier_mf_path.json")

NUMSTR = re.compile(r"[\d,./-]+")
FRAC = re.compile(r"^\d+/\d+$")
TOL = 1e-6


def nums_in_text(text):
    num, frac = [], []
    for raw in NUMSTR.findall(text):
        r = raw.replace(",", "").strip()
        if not r:
            continue
        if FRAC.match(r):
            frac.append(r)
            continue
        try:
            num.append(float(r))
        except ValueError:
            pass
    return {"num": num, "frac": frac}


def hit_index(target, col):
    if target is None:
        return -1
    for i, v in enumerate(col):
        if v is not None and abs(v - target) <= TOL:
            return i
    return -1


def path_of(mf, vpvals, chainnum):
    if mf is None:
        return "none"
    if hit_index(mf, vpvals) >= 0:
        return "vp_hit"
    if any(abs(v - mf) <= TOL for v in chainnum):
        return "chain_only"
    return "neither"


def load(f):
    d = {}
    for line in open(f):
        r = json.loads(line)
        d[r["qid"]] = r
    return d


def main():
    chains = load(CHAIN_F)
    v1 = load(VP1_F)
    v2 = load(VP2_F)

    rows = []
    for q in sorted(chains):
        chainnum = nums_in_text(chains[q]["text"])["num"]
        a, b = v1[q], v2[q]

        def pack(v):
            mf = v.get("model_final")
            vpvals = [x["value"] for x in v["vp"]]
            return {
                "mf": mf,
                "method": v.get("model_final_method"),
                "label": v.get("label"),
                "v4_label": v.get("v4_label"),
                "vp_vals": vpvals,
                "vp_hit_idx": hit_index(mf, vpvals),
                "mf_in_chain": mf is not None and any(abs(x - mf) <= TOL for x in chainnum),
                "path": path_of(mf, vpvals, chainnum),
            }

        A, B = pack(a), pack(b)
        mf_equal = (A["mf"] is None and B["mf"] is None) or (
            A["mf"] is not None and B["mf"] is not None and abs(A["mf"] - B["mf"]) <= TOL)
        method_equal = A["method"] == B["method"]
        path_same = A["path"] == B["path"]
        rows.append({
            "qid": q,
            "A_p761": A,
            "B_p762": B,
            "mf_equal": mf_equal,
            "method_equal": method_equal,
            "path_same": path_same,
            "label_pair": {"p761_label": A["label"], "p762_v4_label": B["v4_label"]},
        })

    summary = {
        "questions": len(rows),
        "mf_equal_qids": [r["qid"] for r in rows if r["mf_equal"]],
        "mf_diff_qids": [r["qid"] for r in rows if not r["mf_equal"]],
        "method_diff_qids": [r["qid"] for r in rows if not r["method_equal"]],
        "path_diff_qids": [r["qid"] for r in rows if not r["path_same"]],
        "path_counter_A": {},
        "path_counter_B": {},
        "label_pair_counter": {},
    }
    for r in rows:
        summary["path_counter_A"][r["A_p761"]["path"]] = summary["path_counter_A"].get(r["A_p761"]["path"], 0) + 1
        summary["path_counter_B"][r["B_p762"]["path"]] = summary["path_counter_B"].get(r["B_p762"]["path"], 0) + 1
        lp = "%s/%s" % (r["label_pair"]["p761_label"], r["label_pair"]["p762_v4_label"])
        summary["label_pair_counter"][lp] = summary["label_pair_counter"].get(lp, 0) + 1

    json.dump({"summary": summary, "rows": rows}, open(OUT_F, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("\n--- mf 或路径不一致题 ---")
    for r in rows:
        if not r["mf_equal"] or not r["path_same"]:
            A, B = r["A_p761"], r["B_p762"]
            print("q%d mf_equal=%s path_same=%s | A mf=%s method=%s path=%s | B mf=%s method=%s path=%s"
                  % (r["qid"], r["mf_equal"], r["path_same"], A["mf"], A["method"], A["path"],
                     B["mf"], B["method"], B["path"]))


if __name__ == "__main__":
    main()
