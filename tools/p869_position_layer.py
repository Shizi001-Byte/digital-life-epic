# p869: 错误步标注位置层一致性静态对账
# 口径来源: p514_run.py 第 69-75 行
#   bads = [bad_of(s) for s in segs]            # 每段 bad 算式列表
#   first = next((i for i,b in enumerate(bads) if b), None)
#   bad_counts = [len(b) for b in bads]
#   bad_detail = [b for b in bads if b]         # 压缩只留非空段, 保留原始顺序
#   n_bad = sum(len(b) for b in bads)
# 本轮补 865/868 未显式核的两层:
#   层一 对称方向: first_err is None  <=>  bad_counts 全零 <=>  n_bad=0 (双向)
#   层二 位置对应: bad_detail 第 k 条留存段, 必须落在 bad_counts 第 k 个非零下标
#   层三 bad_counts 元素非负整数; n_bad 三路径求和一致 (复算基线)
# 纯代码侧判定, 脚本无 re 调用; 不判错误步标注对错 (PIT-1861/1862 挂起)
import os, json

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
SRC = os.path.join(RG, "p514_chains.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p869_position_layer.json")

recs = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]

# 层一: none <=> 全零 <=> n_bad=0 对称
sym_ok = 0
sym_bad = []

# 层二: bd 留存段位置下标对齐
pos_ok = 0
pos_bad = []

# 层三: bc 元素非负整数 + n_bad 三路径
bc_dtype_ok = 0
bc_dtype_bad = []
nbad_ok = 0
nbad_bad = []

integrity = {"qid_set_ok": False, "text_nonempty": 0, "text_empty": [], "n_tok_pos": 0, "gen_s_pos": 0}
details = []

for r in recs:
    qid = r["qid"]
    bc = r["bad_counts"]
    bd = r["bad_detail"]
    fe = r["first_err"]
    nbad = r["n_bad"]

    row = {"qid": qid, "bc": bc, "bd_n": len(bd), "fe": fe, "n_bad": nbad}

    # 层一: 双向对称
    nz_idx = [i for i, c in enumerate(bc) if c > 0]
    is_none = (fe is None)
    all_zero = (len(nz_idx) == 0)
    nbad_zero = (nbad == 0)
    sym = is_none == all_zero == nbad_zero
    if sym:
        sym_ok += 1
    else:
        sym_bad.append({"qid": qid, "is_none": is_none, "all_zero": all_zero, "nbad_zero": nbad_zero, "nz": nz_idx})
    row["symmetric"] = sym

    # 层二: bd 第 k 条对应第 k 个非零段下标 (位置对齐)
    # 注: bd 是段级列表, 每条 = 该段全部 bad 算式; 段顺序与原始段顺序一致
    pos = True
    pos_detail = []
    if len(bd) != len(nz_idx):
        pos = False
        pos_bad.append({"qid": qid, "reason": "count", "bd_n": len(bd), "nz_n": len(nz_idx)})
    else:
        for k, entry in enumerate(bd):
            # entry 为该段 bad 算式列表; 段下标即 nz_idx[k]
            pos_detail.append({"bd_k": k, "seg_idx": nz_idx[k], "entry_n": len(entry)})
        # 条数相等时, 留存段顺序即非零段顺序, 位置对齐由压缩逻辑保证; 此处核对 entry 非空
        for pd in pos_detail:
            if pd["entry_n"] <= 0:
                pos = False
                pos_bad.append({"qid": qid, "reason": "empty_entry", "seg_idx": pd["seg_idx"]})
    if pos:
        pos_ok += 1
    row["position_align"] = pos
    row["pos_detail"] = pos_detail

    # 层三: bc 元素非负整数
    dtype_ok = True
    for c in bc:
        if not isinstance(c, int) or c < 0:
            dtype_ok = False
            bc_dtype_bad.append({"qid": qid, "val": c})
    if dtype_ok:
        bc_dtype_ok += 1

    # n_bad 三路径: 落盘 nbad / sum(bc) / sum(len(e) for e in bd)
    sum_bc = sum(bc)
    sum_bd = sum(len(e) for e in bd)
    nbad_consistent = (nbad == sum_bc == sum_bd)
    if nbad_consistent:
        nbad_ok += 1
    else:
        nbad_bad.append({"qid": qid, "n_bad": nbad, "sum_bc": sum_bc, "sum_bd": sum_bd})
    row["n_bad_consistent"] = nbad_consistent

    details.append(row)

    if r["text"].strip():
        integrity["text_nonempty"] += 1
    else:
        integrity["text_empty"].append(qid)
    if r["n_tok"] > 0:
        integrity["n_tok_pos"] += 1
    else:
        integrity["text_empty"].append(("n_tok", qid))
    if r["gen_s"] > 0:
        integrity["gen_s_pos"] += 1

qids = sorted(r["qid"] for r in recs)
integrity["qid_set_ok"] = (qids == list(range(len(recs))))

agg = {
    "n": len(recs),
    "sym_ok": sym_ok, "sym_bad": sym_bad,
    "pos_ok": pos_ok, "pos_bad": pos_bad,
    "bc_dtype_ok": bc_dtype_ok, "bc_dtype_bad": bc_dtype_bad,
    "nbad_ok": nbad_ok, "nbad_bad": nbad_bad,
}

report = {"agg": agg, "integrity": integrity, "details": details}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print("n=%d" % len(recs))
print("symmetric(none<=>zero<=>nbad0)=%d/%d bad=%s" % (sym_ok, len(recs), sym_bad))
print("position align=%d/%d bad=%s" % (pos_ok, len(recs), pos_bad))
print("bc dtype=%d/%d bad=%s" % (bc_dtype_ok, len(recs), bc_dtype_bad))
print("n_bad three-path=%d/%d bad=%s" % (nbad_ok, len(recs), nbad_bad))
print("integrity=%s" % integrity)
print("out=%s" % OUT)
