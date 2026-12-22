# p913 三线索方差分解（题间 vs 题内步间）+ 题内步间变异按标签分组对照（20 题，静态，纯代码侧，无正则）
# 主线 B 命题：判决机制③「注意力弥散导致 logits 无步骤级特异性」。本轮不看值能否分对错，
#   只看线索变异落在哪一层——题间（不同题之间）还是题内（同一条链各步之间）。
#   若题内步间方差相对题间方差极小，说明线索几乎不随步骤变化，步骤级无特异性。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD/OK）；UNJ/None 单列不并入。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题收集 vp 内有限值；题级均值 m_q；全局均值 G。
#   题间方差 between = 题级均值样本方差（stdev²，n>=2）。
#   题内方差 within = Σ_q Σ_i (x_qi - m_q)² / (N - Q)，N>Q。
#   方差比 ratio = between / within（within>0；否则 None）。
#   按标签分组：组内每题步间 std（n>=2）取 mean/median/std；组内混合残差 std（点相对本题均值）；组内题均值 std。
# 两层：overall 方差分解；按标签分组步间变异对照。
# 跨载体按 qid 配对：题均值差、标签一致与否。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出量记 None。
import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]


def load_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def code_label(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def finite_num(x):
    if x is None or isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    if x != x or abs(x) == float("inf"):
        return False
    return True


def mean(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.mean(vals)


def median(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.median(vals)


def stdev(vals):
    vals = [v for v in vals if finite_num(v)]
    if len(vals) < 2:
        return None
    return statistics.stdev(vals)


def per_carrier(rows):
    # 每题每线索有限值列表
    qvals = {c: {} for c in CLUES}
    qlabel = {}
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        qlabel[qid] = r.get("v4_label")
        vps = r.get("vp") or []
        for c in CLUES:
            vals = [vp.get(c) for vp in vps]
            vals = [v for v in vals if finite_num(v)]
            qvals[c][qid] = vals

    overall = {}
    grouped = {"BAD": {}, "OK": {}}
    for c in CLUES:
        qd = qvals[c]
        qids = sorted(qd)
        # 题级均值
        qmean = {q: mean(qd[q]) for q in qids}
        qmean = {q: v for q, v in qmean.items() if v is not None}
        m_q = list(qmean.values())
        allpts = [v for q in qids for v in qd[q]]
        Q = len(m_q)
        N = len(allpts)
        between = None
        if Q >= 2:
            between = stdev(m_q) ** 2
        resid = 0.0
        for q in qids:
            mv = qmean.get(q)
            if mv is None:
                continue
            for v in qd[q]:
                resid += (v - mv) ** 2
        within = None
        if N > Q:
            within = resid / (N - Q)
        ratio = None
        if between is not None and within is not None and within > 0:
            ratio = between / within
        overall[c] = {
            "Q": Q, "N": N,
            "global_mean": mean(allpts),
            "between_var": between,
            "within_var": within,
            "ratio_bw_over_within": ratio,
            "qmean": qmean,
        }

        # 按标签分组步间变异
        for grp in ["BAD", "OK"]:
            g_ids = [q for q in qids if qlabel.get(q) == grp]
            per_q_std = []
            g_resid = []
            g_qmean = []
            for q in g_ids:
                vals = qd[q]
                mv = mean(vals)
                if len(vals) >= 2 and mv is not None:
                    per_q_std.append(statistics.stdev(vals))
                if mv is not None:
                    g_qmean.append(mv)
                    for v in vals:
                        g_resid.append(v - mv)
            grouped[grp][c] = {
                "n_q": len(g_ids),
                "n_point": sum(len(qd[q]) for q in g_ids),
                "per_q_std_mean": mean(per_q_std),
                "per_q_std_median": median(per_q_std),
                "per_q_std_stdev": stdev(per_q_std),
                "qmean_std": stdev(g_qmean),
                "mixed_resid_std": stdev(g_resid),
            }

    return {"overall": overall, "grouped": grouped, "qlabel": qlabel}


def cross_carrier(a, b):
    pairs = []
    match = 0
    for q in sorted(set(a["qlabel"]) & set(b["qlabel"])):
        la, lb = a["qlabel"].get(q), b["qlabel"].get(q)
        lm = la == lb
        match += 1 if lm else 0
        cdiff = {}
        for c in CLUES:
            ma = a["overall"][c]["qmean"].get(q)
            mb = b["overall"][c]["qmean"].get(q)
            cdiff[c] = None if (ma is None or mb is None) else ma - mb
        pairs.append({"qid": q, "label_a": la, "label_b": lb, "label_match": lm, "qmean_diff": cdiff})
    return {"n_paired": match, "n_label_match": match, "pairs": pairs}


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES,
                    "note": "v4_label 可判纳入；UNJ/None 单列；纯代码侧无正则；不做显著性推断"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        loaded[key] = rows
        out["carriers"][key] = per_carrier(rows)
    out["cross"] = cross_carrier(out["carriers"]["p761"], out["carriers"]["p762"])
    dst = os.path.join(REPORTS, "p913_clue_variance_decomp.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        ov = out["carriers"][key]["overall"]
        gp = out["carriers"][key]["grouped"]
        for c in CLUES:
            o = ov[c]
            print(key, c, "Q", o["Q"], "N", o["N"],
                  "between", round(o["between_var"], 6) if o["between_var"] is not None else None,
                  "within", round(o["within_var"], 6) if o["within_var"] is not None else None,
                  "ratio", round(o["ratio_bw_over_within"], 4) if o["ratio_bw_over_within"] is not None else None)
            for grp in ["BAD", "OK"]:
                g = gp[grp][c]
                print("    ", grp, "n_q", g["n_q"], "n_point", g["n_point"],
                      "per_q_std", round(g["per_q_std_mean"], 5) if g["per_q_std_mean"] is not None else None,
                      "qmean_std", round(g["qmean_std"], 5) if g["qmean_std"] is not None else None,
                      "resid_std", round(g["mixed_resid_std"], 5) if g["mixed_resid_std"] is not None else None)
    print("cross paired", out["cross"]["n_paired"], "label_match", out["cross"]["n_label_match"])


if __name__ == "__main__":
    main()
