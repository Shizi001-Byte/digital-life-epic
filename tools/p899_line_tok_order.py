#!/usr/bin/env python3
# p899_vp_line_tok_order.py
# 899 轮：vp 落值点 line/tok 位置映射序关系健全性静态普查（纯代码侧，无 re 调用）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）。
# 核查：同 line 内 tok 非降、跨 line 相邻 tok 非降、同坐标重复、采集顺序与 (line,tok) 排序一致、
#       跨载体坐标序列配对、按 v4_label 分组对照。
# 口径：只核字段层位置映射健全性，不重判末值对错与标注对错（对错挂起 PIT-1861/1862）。
import json, os, math

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def is_int_like(x):
    if isinstance(x, bool):
        return False
    if isinstance(x, int):
        return True
    return isinstance(x, float) and math.isfinite(x) and x.is_integer()


def clue_mean(vp, field):
    vals = [m[field] for m in vp if isinstance(m[field], (int, float)) and not isinstance(m[field], bool) and math.isfinite(m[field])]
    return sum(vals) / len(vals) if vals else None


def audit_q(r):
    q = r["qid"]
    vp = r.get("vp", [])
    res = {
        "qid": q,
        "v4_label": r.get("v4_label"),
        "label": r.get("label"),
        "n_vp": len(vp),
        "type_bad": [],
        "raw_order_sorted": None,
        "same_line_rows": 0,
        "same_line_vp": 0,
        "dup_coord": 0,
        "within_line_inv_pairs": 0,
        "cross_line_inv_pairs": 0,
        "same_line_tok_spans": [],
        "detail": [],
    }
    if len(vp) == 0:
        res["raw_order_sorted"] = True
        return res

    coords = []
    for i, m in enumerate(vp):
        ln, tk = m.get("line"), m.get("tok")
        if not (is_int_like(ln) and is_int_like(tk)):
            res["type_bad"].append({"idx": i, "line": ln, "tok": tk})
        coords.append((ln, tk, m.get("value")))

    if res["type_bad"]:
        return res

    ordered = sorted(coords, key=lambda c: (c[0], c[1]))
    res["raw_order_sorted"] = [(c[0], c[1]) for c in coords] == [(c[0], c[1]) for c in ordered]

    # 同 line 分组
    by_line = {}
    for ln, tk, val in ordered:
        by_line.setdefault(ln, []).append(tk)
    for ln, toks in by_line.items():
        if len(toks) >= 2:
            res["same_line_rows"] += 1
            res["same_line_vp"] += len(toks)
            res["same_line_tok_spans"].append(max(toks) - min(toks))
            for j in range(1, len(toks)):
                if toks[j] < toks[j - 1]:
                    res["within_line_inv_pairs"] += 1
                if toks[j] == toks[j - 1]:
                    res["dup_coord"] += 1
    # 跨 line 相邻点 tok 非降
    for j in range(1, len(ordered)):
        ln0, tk0, _ = ordered[j - 1]
        ln1, tk1, _ = ordered[j]
        if ln1 > ln0 and tk1 < tk0:
            res["cross_line_inv_pairs"] += 1

    res["detail"] = [
        {"line": ln, "tok": tk, "value": val} for ln, tk, val in ordered
    ]

    # 坐标去重对照：同 (line,tok) 只留首条，重算题级线索均值，看重复登记的加权幅度
    seen = {}
    for m in vp:
        key = (m["line"], m["tok"])
        if key not in seen:
            seen[key] = m
    dedup_vp = list(seen.values())
    dedup_n = len(dedup_vp)
    res["dedup_n_vp"] = dedup_n
    res["dedup_mean"] = {}
    for fld in ["ent", "top1_p", "digit_lp_mean"]:
        raw = clue_mean(vp, fld)
        ded = clue_mean(dedup_vp, fld)
        res["dedup_mean"][fld] = {
            "raw": round(raw, 4) if raw is not None else None,
            "dedup": round(ded, 4) if ded is not None else None,
            "delta": round(ded - raw, 4) if raw is not None and ded is not None else None,
        }
    return res


def audit_carrier(rows, carrier):
    qs = [audit_q(r) for r in rows]
    n = len(qs)
    n_order = sum(1 for q in qs if q["raw_order_sorted"])
    n_sameline = sum(1 for q in qs if q["same_line_rows"] > 0)
    n_inv = sum(1 for q in qs if q["within_line_inv_pairs"] > 0 or q["cross_line_inv_pairs"] > 0)
    n_dup = sum(1 for q in qs if q["dup_coord"] > 0)
    n_typebad = sum(1 for q in qs if q["type_bad"])
    by_label = {}
    max_delta = {}
    for q in qs:
        g = q["v4_label"]
        slot = by_label.setdefault(g, {"n": 0, "order_ok": 0, "sameline": 0, "inv": 0, "dup": 0})
        slot["n"] += 1
        if q["raw_order_sorted"]:
            slot["order_ok"] += 1
        if q["same_line_rows"] > 0:
            slot["sameline"] += 1
        if q["within_line_inv_pairs"] > 0 or q["cross_line_inv_pairs"] > 0:
            slot["inv"] += 1
        if q["dup_coord"] > 0:
            slot["dup"] += 1
        for fld, mm in q.get("dedup_mean", {}).items():
            if mm["delta"] is not None:
                cur = max_delta.get(fld, (0.0, None))
                if abs(mm["delta"]) > abs(cur[0]):
                    max_delta[fld] = (mm["delta"], q["qid"])
    max_delta_out = {k: {"delta": v[0], "qid": v[1]} for k, v in max_delta.items()}
    return {
        "carrier": carrier,
        "n_q": n,
        "vp_member_total": sum(q["n_vp"] for q in qs),
        "raw_order_sorted_q": n_order,
        "same_line_q": n_sameline,
        "inv_order_q": n_inv,
        "dup_coord_q": n_dup,
        "type_bad_q": n_typebad,
        "total_within_inv_pairs": sum(q["within_line_inv_pairs"] for q in qs),
        "total_cross_inv_pairs": sum(q["cross_line_inv_pairs"] for q in qs),
        "total_dup_coord": sum(q["dup_coord"] for q in qs),
        "by_label": by_label,
        "max_dedup_delta": max_delta_out,
        "questions": [
            {k: v for k, v in q.items() if k != "detail"} for q in qs
        ],
    }


def cross(rows761, rows762):
    a = {r["qid"]: r["vp"] for r in rows761}
    b = {r["qid"]: r["vp"] for r in rows762}
    res = {"n_equal_len": 0, "len_diff": [], "line_seq_equal": 0, "line_seq_diff": [],
           "tok_seq_equal": 0, "tok_seq_diff": []}
    for q in range(20):
        va = sorted((m["line"], m["tok"]) for m in a[q])
        vb = sorted((m["line"], m["tok"]) for m in b[q])
        if len(va) == len(vb):
            res["n_equal_len"] += 1
        else:
            res["len_diff"].append({"qid": q, "len761": len(va), "len762": len(vb)})
        la = [c[0] for c in va]
        lb = [c[0] for c in vb]
        ta = [c[1] for c in va]
        tb = [c[1] for c in vb]
        if la == lb:
            res["line_seq_equal"] += 1
        else:
            res["line_seq_diff"].append({"qid": q, "v761": la, "v762": lb})
        if ta == tb:
            res["tok_seq_equal"] += 1
        else:
            res["tok_seq_diff"].append({"qid": q, "v761": ta, "v762": tb})
    return res


def main():
    r761 = load(F761)
    r762 = load(F762)
    out = {
        "p761": audit_carrier(r761, "v3"),
        "p762": audit_carrier(r762, "v4_replay"),
        "cross": cross(r761, r762),
    }
    with open(os.path.join(REPORTS, "p899_line_tok_order.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps({
        "p761": {k: v for k, v in out["p761"].items() if k != "questions"},
        "p762": {k: v for k, v in out["p762"].items() if k != "questions"},
        "cross": {k: v for k, v in out["cross"].items() if "diff" not in k},
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
