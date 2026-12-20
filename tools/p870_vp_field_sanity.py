#!/usr/bin/env python3
# p870_vp_field_sanity.py
# 870 轮：两载体 vp 采集点字段健全性静态核查（纯代码侧，无 re 调用）。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）、p514_chains.jsonl。
# 核查：顶层字段/取值域、vp 成员字段类型与有限性、line/tok 边界对账、两载体交叉现象。
# 口径：只核字段层健全性，不重判末值对错与标注对错（对错挂起 PIT-1861/1862）。
import json, math, os

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
F514 = os.path.join(REPORTS, "p514_chains.jsonl")

VP_FIELDS = ["value", "line", "tok", "ent", "top1_p", "top1_is_digit", "digit_lp_mean"]
LABEL_DOMAIN = {"OK", "BAD", "UNJ"}
NUMERIC_FINITE = ["value", "ent", "top1_p", "digit_lp_mean"]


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


def num_finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def audit_carrier(rows, chains, carrier, same_carrier):
    # same_carrier: 该载体 vp 坐标是否与 p514 旧链同载体。p762=v4 旧链重放=True；
    # p761=v3 新采样、正文未回存，line/tok 与 p514 跨载体不可比，越界只记现象不记缺陷。
    out = {
        "carrier": carrier,
        "same_carrier_as_chain": same_carrier,
        "n_q": len(rows),
        "qid_continuous": False,
        "nvp_match": 0, "nvp_bad": [],
        "label_domain_ok": 0, "label_bad": [],
        "vp_field_ok": 0, "vp_field_bad": [],
        "value_ok": 0, "line_ok": 0, "tok_ok": 0,
        "ent_ok": 0, "top1p_ok": 0, "digitlp_ok": 0, "digitbool_ok": 0,
        "line_boundary_ok": 0, "line_boundary_bad": [],
        "tok_boundary_ok": 0, "tok_boundary_bad": [],
        "cross_line_oob": [], "cross_tok_oob": [],
        "zero_vp_qids": [],
        "vp_member_total": 0,
        "label_counter": {}, "v4_counter": {},
    }
    qids = [r["qid"] for r in rows]
    out["qid_continuous"] = sorted(qids) == list(range(20)) and len(set(qids)) == 20
    chain_by_q = {c["qid"]: c for c in chains}

    for r in rows:
        q = r["qid"]
        vp = r.get("vp", [])
        # 顶层：n_vp 与 len(vp)
        if r.get("n_vp") == len(vp):
            out["nvp_match"] += 1
        else:
            out["nvp_bad"].append({"qid": q, "n_vp": r.get("n_vp"), "len": len(vp)})
        # 标签取值域
        if r.get("label") in LABEL_DOMAIN and r.get("v4_label") in LABEL_DOMAIN:
            out["label_domain_ok"] += 1
        else:
            out["label_bad"].append({"qid": q, "label": r.get("label"), "v4_label": r.get("v4_label")})
        out["label_counter"][r.get("label")] = out["label_counter"].get(r.get("label"), 0) + 1
        out["v4_counter"][r.get("v4_label")] = out["v4_counter"].get(r.get("v4_label"), 0) + 1

        if len(vp) == 0:
            out["zero_vp_qids"].append(q)

        c = chain_by_q.get(q)
        text_lines = len(c["text"].split("\n")) if c else None
        n_tok = c.get("n_tok") if c else None

        for i, m in enumerate(vp):
            out["vp_member_total"] += 1
            miss = [f for f in VP_FIELDS if f not in m]
            if miss:
                out["vp_field_bad"].append({"qid": q, "idx": i, "missing": miss})
            else:
                out["vp_field_ok"] += 1
            # value
            if num_finite(m.get("value")):
                out["value_ok"] += 1
            # line：非负整数且 >=1
            if is_int_like(m.get("line")) and m["line"] >= 1:
                out["line_ok"] += 1
            # tok：非负整数
            if is_int_like(m.get("tok")) and m["tok"] >= 0:
                out["tok_ok"] += 1
            # ent 有限非负
            if num_finite(m.get("ent")) and m["ent"] >= 0:
                out["ent_ok"] += 1
            # top1_p 有限且 [0,1]
            if num_finite(m.get("top1_p")) and 0 <= m["top1_p"] <= 1:
                out["top1p_ok"] += 1
            # digit_lp_mean 有限（可负）
            if num_finite(m.get("digit_lp_mean")):
                out["digitlp_ok"] += 1
            # top1_is_digit 布尔
            if isinstance(m.get("top1_is_digit"), bool):
                out["digitbool_ok"] += 1
            # 边界对账（对 p514）
            if c is not None:
                line_ok = is_int_like(m.get("line")) and 1 <= m["line"] <= text_lines
                tok_ok = is_int_like(m.get("tok")) and n_tok is not None and 0 <= m["tok"] <= n_tok
                if same_carrier:
                    if line_ok:
                        out["line_boundary_ok"] += 1
                    else:
                        out["line_boundary_bad"].append({"qid": q, "idx": i, "line": m.get("line"), "text_lines": text_lines})
                    if tok_ok:
                        out["tok_boundary_ok"] += 1
                    else:
                        out["tok_boundary_bad"].append({"qid": q, "idx": i, "tok": m.get("tok"), "n_tok": n_tok})
                else:
                    # 跨载体：越界只记录现象，不计入同载体边界缺陷
                    if not line_ok:
                        out["cross_line_oob"].append({"qid": q, "idx": i, "line": m.get("line"), "text_lines": text_lines})
                    if not tok_ok:
                        out["cross_tok_oob"].append({"qid": q, "idx": i, "tok": m.get("tok"), "n_tok": n_tok})
    return out


def cross(rows761, rows762):
    a = {r["qid"]: r for r in rows761}
    b = {r["qid"]: r for r in rows762}
    res = {"n_equal_len": 0, "len_diff": [], "value_seq_equal": 0, "value_seq_diff": []}
    for q in range(20):
        va = [m["value"] for m in a[q]["vp"]]
        vb = [m["value"] for m in b[q]["vp"]]
        if len(va) == len(vb):
            res["n_equal_len"] += 1
        else:
            res["len_diff"].append({"qid": q, "len761": len(va), "len762": len(vb)})
        if va == vb:
            res["value_seq_equal"] += 1
        else:
            res["value_seq_diff"].append({"qid": q, "v761": va, "v762": vb})
    return res


def main():
    r761 = load(F761)
    r762 = load(F762)
    chains = load(F514)
    out = {
        "p761": audit_carrier(r761, chains, "v3", False),
        "p762": audit_carrier(r762, chains, "v4_replay", True),
        "cross": cross(r761, r762),
        "chains_n": len(chains),
    }
    # 完整性：p514 text 非空、n_tok/gen_s 正
    integ = {"qid_continuous": sorted(c["qid"] for c in chains) == list(range(20)),
             "text_nonempty": sum(1 for c in chains if c.get("text")),
             "n_tok_pos": sum(1 for c in chains if isinstance(c.get("n_tok"), int) and c["n_tok"] > 0),
             "gen_s_pos": sum(1 for c in chains if isinstance(c.get("gen_s"), (int, float)) and c["gen_s"] > 0)}
    out["integrity"] = integ
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "p870_vp_field_sanity.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
