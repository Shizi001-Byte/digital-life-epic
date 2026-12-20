# p868: ent 熵值结构健全性 + 步/段错位对齐 + first_err 取值域静态对账
# 口径来源: p514_run.py 第 67-76 行
#   ep = split_by(text, pieces); n_steps = len(ep)
#   segs = segs_of(text, pieces, ep); bads = [bad_of(s) for s in segs]   # 段数 = n_steps+1
#   ents 长度 = len(ep) = n_steps; bad_counts 长度 = len(segs) = n_steps+1
#   first = next((i for i,b in enumerate(bads) if b), None)
#   bad_detail = [b for b in bads if b]  # 压缩只留非空段, 保留原始顺序
#   n_bad = sum(len(b) for b in bads)
# 本轮只做字段层结构健全性与对齐; 不判 ent 口径对错(PIT-1783 挂起待 raw logits 回算)
import os, json, math

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
SRC = os.path.join(RG, "p514_chains.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p868_ent_sanity_alignment.json")

recs = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]

ent_len_ok = 0
ent_len_bad = []
ent_finite_ok = 0
ent_nonfinite = []
ent_nonneg_ok = 0
ent_neg = []
ent_zero_qids = []
ent_min = None
ent_max = None

align_ok = 0
align_bad = []

fe_ok = 0
fe_bad = []
fe_none = 0
fe_hit = []

bridge_ok = 0
bridge_bad = []

integrity = {"qid_set_ok": False, "n_tok_pos": 0, "gen_s_pos": 0, "n_tok_bad": [], "gen_s_bad": []}
details = []

for r in recs:
    qid = r["qid"]
    nsteps = r["n_steps"]
    ents = r["ents"]
    bc = r["bad_counts"]
    bd = r["bad_detail"]
    fe = r["first_err"]
    nbad = r["n_bad"]

    row = {"qid": qid, "n_steps": nsteps, "ents_len": len(ents), "bc_len": len(bc), "bd_len": len(bd), "first_err": fe}

    # 层一: ent 健全性
    if len(ents) == nsteps:
        ent_len_ok += 1
    else:
        ent_len_bad.append(qid)
    finite = True
    nonneg = True
    zero_here = []
    for e in ents:
        if e is None or not math.isfinite(e):
            finite = False
            ent_nonfinite.append({"qid": qid, "val": e})
        else:
            if e < -1e-9:
                nonneg = False
                ent_neg.append({"qid": qid, "val": e})
            if e == 0.0:
                zero_here.append(e)
            if ent_min is None or e < ent_min:
                ent_min = e
            if ent_max is None or e > ent_max:
                ent_max = e
    if finite:
        ent_finite_ok += 1
    if nonneg:
        ent_nonneg_ok += 1
    if zero_here:
        ent_zero_qids.append({"qid": qid, "zero_n": len(zero_here)})

    # 层二: 步/段错位对齐 (bc 比 ents 多一个末段余段)
    align = (len(bc) == nsteps + 1) and (len(ents) == nsteps) and (len(bc) - len(ents) == 1)
    if align:
        align_ok += 1
    else:
        align_bad.append(qid)

    # 层三: first_err 取值域与首非零段
    fe_ok_row = True
    if fe is None:
        fe_none += 1
    else:
        if not isinstance(fe, int) or fe < 0 or fe > len(bc) - 1:
            fe_ok_row = False
            fe_bad.append({"qid": qid, "reason": "range", "fe": fe})
        elif bc[fe] <= 0:
            fe_ok_row = False
            fe_bad.append({"qid": qid, "reason": "not_nonzero", "fe": fe, "bc": bc[fe]})
        else:
            before = bc[:fe]
            if any(b > 0 for b in before):
                fe_ok_row = False
                fe_bad.append({"qid": qid, "reason": "earlier_nonzero", "fe": fe})
            else:
                fe_hit.append({"qid": qid, "fe": fe, "bc": bc[fe]})
    if fe_ok_row:
        fe_ok += 1
    else:
        row["fe_bad"] = True

    # 层四: bad_detail 桥接 (非零段条数 / 条目 bad 条数 / n_bad 求和)
    nonzero_idx = [i for i, c in enumerate(bc) if c > 0]
    bd_bad_count = sum(len(e) for e in bd)
    bridge = (len(bd) == len(nonzero_idx)) and (bd_bad_count == nbad) and (nbad == sum(bc))
    if bridge:
        bridge_ok += 1
    else:
        bridge_bad.append({"qid": qid, "bd_len": len(bd), "nonzero": len(nonzero_idx), "bd_bad_count": bd_bad_count, "n_bad": nbad, "sum_bc": sum(bc)})

    row["align"] = align
    row["bridge"] = bridge
    details.append(row)

    if r["n_tok"] > 0:
        integrity["n_tok_pos"] += 1
    else:
        integrity["n_tok_bad"].append(qid)
    if r["gen_s"] > 0:
        integrity["gen_s_pos"] += 1
    else:
        integrity["gen_s_bad"].append(qid)

qids = sorted(r["qid"] for r in recs)
integrity["qid_set_ok"] = (qids == list(range(len(recs))))

agg = {
    "n": len(recs),
    "ent_len_ok": ent_len_ok, "ent_len_bad": ent_len_bad,
    "ent_finite_ok": ent_finite_ok, "ent_nonfinite": ent_nonfinite,
    "ent_nonneg_ok": ent_nonneg_ok, "ent_neg": ent_neg,
    "ent_min": ent_min, "ent_max": ent_max,
    "ent_zero_qids": ent_zero_qids,
    "align_ok": align_ok, "align_bad": align_bad,
    "fe_ok": fe_ok, "fe_none": fe_none, "fe_hit": fe_hit, "fe_bad": fe_bad,
    "bridge_ok": bridge_ok, "bridge_bad": bridge_bad,
}

report = {"agg": agg, "integrity": integrity, "details": details}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print("n=%d" % len(recs))
print("ent_len=%d/%d bad=%s" % (ent_len_ok, len(recs), ent_len_bad))
print("ent_finite=%d/%d bad=%s" % (ent_finite_ok, len(recs), ent_nonfinite))
print("ent_nonneg=%d/%d bad=%s" % (ent_nonneg_ok, len(recs), ent_neg))
print("ent_min=%s ent_max=%s zero_qids=%s" % (ent_min, ent_max, ent_zero_qids))
print("align=%d/%d bad=%s" % (align_ok, len(recs), align_bad))
print("first_err ok=%d none=%d hit=%s bad=%s" % (fe_ok, fe_none, fe_hit, fe_bad))
print("bridge=%d/%d bad=%s" % (bridge_ok, len(recs), bridge_bad))
print("integrity=%s" % integrity)
print("out=%s" % OUT)
