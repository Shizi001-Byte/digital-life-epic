#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p872 主线：vp 集合对题内终值（model_final / gold_final）成员关系静态台账。

对象：p761（v3 新采样）/ p762（v4 旧链重放）两载体各 20 题。
口径（纯代码侧判定，脚本不调用 re）：
- 数值容差 1e-6；model_final / gold_final 为 None 时记 None，不参与成员计数。
- vp 已按 line 升序落盘，末成员取 vp[-1]。
- mf_in：model_final 是否落在 vp.value 集合内；gf_in 同理对 gold_final。
- last_eq_mf / last_eq_gf：末成员 value 是否等于 mf / gf。
- dup：同一题 vp.value 是否有重复落点（去重后个数 < 成员个数），列出重复值。
- 分层：按 model_final_method（marked / last-line / fraction）汇总 mf_in 率。
- 分叉：两载体 mf_in / gf_in 取值不一致的题单列。
本脚本只做静态集合归属统计，不判抽取规则对错、不判链内对错。
"""
import json
import os

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {
    "v3_p761": "p761_value_points.jsonl",
    "v4_p762": "p762_value_points.jsonl",
}
TOL = 1e-6


def load_rows(fname):
    rows = []
    with open(os.path.join(REP, fname), encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def in_set(x, vals):
    if x is None:
        return None
    for y in vals:
        if abs(x - y) < TOL:
            return True
    return False


def analyze(rows):
    per = []
    for r in rows:
        vp = r.get("vp") or []
        vals = [v["value"] for v in vp]
        mf = r.get("model_final")
        gf = r.get("gold_final")
        uniq = {}
        for v in vals:
            key = round(v, 6)
            uniq[key] = uniq.get(key, 0) + 1
        dup_values = [k for k, c in uniq.items() if c > 1]
        last_val = vals[-1] if vals else None
        mf_in = in_set(mf, vals)
        gf_in = in_set(gf, vals)
        last_eq_mf = None if last_val is None or mf is None else abs(last_val - mf) < TOL
        last_eq_gf = None if last_val is None or gf is None else abs(last_val - gf) < TOL
        per.append({
            "qid": r["qid"],
            "method": r.get("model_final_method"),
            "label": r.get("label"),
            "v4_label": r.get("v4_label"),
            "mf": mf,
            "gf": gf,
            "n_vp": len(vals),
            "mf_in": mf_in,
            "gf_in": gf_in,
            "last_value": last_val,
            "last_eq_mf": last_eq_mf,
            "last_eq_gf": last_eq_gf,
            "n_unique": len(uniq),
            "dup_values": dup_values,
        })
    return per


def summarize(per):
    n = len(per)
    def count(pred):
        return sum(1 for p in per if pred(p))
    mf_in_known = [p for p in per if p["mf_in"] is not None]
    gf_in_known = [p for p in per if p["gf_in"] is not None]
    by_method = {}
    for p in per:
        m = p["method"]
        slot = by_method.setdefault(m, {"total": 0, "mf_in": 0, "gf_in": 0, "known": 0})
        slot["total"] += 1
        if p["mf_in"]:
            slot["mf_in"] += 1
        if p["gf_in"]:
            slot["gf_in"] += 1
        if p["mf_in"] is not None:
            slot["known"] += 1
    return {
        "n_questions": n,
        "zero_vp_qids": [p["qid"] for p in per if p["n_vp"] == 0],
        "mf_in": count(lambda p: p["mf_in"] is True),
        "mf_in_denominator": len(mf_in_known),
        "gf_in": count(lambda p: p["gf_in"] is True),
        "gf_in_denominator": len(gf_in_known),
        "last_eq_mf": count(lambda p: p["last_eq_mf"] is True),
        "last_eq_gf": count(lambda p: p["last_eq_gf"] is True),
        "dup_qids": [p["qid"] for p in per if p["dup_values"]],
        "by_method": by_method,
    }


def main():
    result = {"carriers": {}, "cross": {}}
    per_map = {}
    for tag, fname in FILES.items():
        rows = load_rows(fname)
        per = analyze(rows)
        per_map[tag] = per
        result["carriers"][tag] = {"summary": summarize(per), "per_question": per}

    a = {p["qid"]: p for p in per_map["v3_p761"]}
    b = {p["qid"]: p for p in per_map["v4_p762"]}
    mf_in_split = []
    gf_in_split = []
    method_split = []
    for q in sorted(a):
        if a[q]["mf_in"] != b[q]["mf_in"]:
            mf_in_split.append({"qid": q, "v3": a[q]["mf_in"], "v4": b[q]["mf_in"],
                                 "v3_mf": a[q]["mf"], "v4_mf": b[q]["mf"]})
        if a[q]["gf_in"] != b[q]["gf_in"]:
            gf_in_split.append({"qid": q, "v3": a[q]["gf_in"], "v4": b[q]["gf_in"],
                                 "v3_gf": a[q]["gf"], "v4_gf": b[q]["gf"]})
        if a[q]["method"] != b[q]["method"]:
            method_split.append({"qid": q, "v3": a[q]["method"], "v4": b[q]["method"]})
    result["cross"] = {
        "mf_in_split": mf_in_split,
        "gf_in_split": gf_in_split,
        "method_split": method_split,
    }

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                       "p872_vp_member_membership.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    print(json.dumps(result["carriers"], ensure_ascii=False, indent=2))
    print("CROSS", json.dumps(result["cross"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
