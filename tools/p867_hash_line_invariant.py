# p867: has_hash 字段忠实度 + n_steps/n_steps_line 切点集合不变量静态对账
# 口径来源: p514_run.py 第 68/71/74-76 行
#   ep = split_by(text, pieces)            -> n_steps = len(ep)
#   el = split_by(text, pieces, True)    -> n_steps_line = len(el), el 切点集 包含 ep 切点集
#   has_hash = ("####" in text)          # 第 76 行字面 in 判断
# 本轮只做记录字段 + text 字面可推的不变量; 不复刻 PUNCT 切点枚举(需 token 化器, 挂起)
import os, json

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
SRC = os.path.join(RG, "p514_chains.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p867_hash_line_invariant.json")

recs = [json.loads(l) for l in open(SRC, encoding="utf-8") if l.strip()]

hash_match = 0
hash_mismatch = []
line_ge_steps = 0
line_lt_steps = []
nl_ge_dh = 0
nl_lt_dh = []
hash_count_dist = {}
tail_hash = []
dh_zero = 0
dh_pos = 0
zero_steps_qids = []
integrity = {"qid_set_ok": False, "n_tok_pos": 0, "gen_s_pos": 0, "n_tok_bad": [], "gen_s_bad": []}
details = []

for r in recs:
    t = r["text"]
    qid = r["qid"]
    nsteps = r["n_steps"]
    line = r["n_steps_line"]
    nl = t.count("\n")
    hash_n = t.count("####")
    dh = line - nsteps

    # 层一: has_hash 忠实度(代码字面 in)
    literal = ("####" in t)
    if literal == bool(r["has_hash"]):
        hash_match += 1
    else:
        hash_mismatch.append(qid)
    hash_count_dist[str(hash_n)] = hash_count_dist.get(str(hash_n), 0) + 1
    if hash_n > 0:
        tail_hash.append({"qid": qid, "tail": t[-24:].replace("\n", "|")})

    # 层二: 切点集合不变量
    if line >= nsteps:
        line_ge_steps += 1
    else:
        line_lt_steps.append(qid)
    if nl >= dh:
        nl_ge_dh += 1
    else:
        nl_lt_dh.append(qid)

    if dh == 0:
        dh_zero += 1
    else:
        dh_pos += 1
    if nsteps == 0:
        zero_steps_qids.append(qid)

    if r["n_tok"] > 0:
        integrity["n_tok_pos"] += 1
    else:
        integrity["n_tok_bad"].append(qid)
    if r["gen_s"] > 0:
        integrity["gen_s_pos"] += 1
    else:
        integrity["gen_s_bad"].append(qid)

    details.append({
        "qid": qid, "n_steps": nsteps, "n_steps_line": line, "dh": dh,
        "nl": nl, "hash_count": hash_n, "has_hash": bool(r["has_hash"]),
        "hash_match": literal == bool(r["has_hash"]),
        "nl_ge_dh": nl >= dh, "line_ge_steps": line >= nsteps,
    })

qids = sorted(r["qid"] for r in recs)
integrity["qid_set_ok"] = (qids == list(range(len(recs))))

agg = {
    "n": len(recs),
    "hash_match": hash_match,
    "hash_mismatch": hash_mismatch,
    "line_ge_steps": line_ge_steps,
    "line_lt_steps": line_lt_steps,
    "nl_ge_dh": nl_ge_dh,
    "nl_lt_dh": nl_lt_dh,
    "hash_count_dist": hash_count_dist,
    "dh_zero": dh_zero,
    "dh_pos": dh_pos,
    "zero_steps_qids": zero_steps_qids,
    "tail_hash": tail_hash,
}

report = {"agg": agg, "integrity": integrity, "details": details}
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print("n=%d" % len(recs))
print("hash_match=%d/%d mismatch=%s" % (hash_match, len(recs), hash_mismatch))
print("line>=steps: %d/%d bad=%s" % (line_ge_steps, len(recs), line_lt_steps))
print("nl>=dh: %d/%d bad=%s" % (nl_ge_dh, len(recs), nl_lt_dh))
print("hash_count_dist=%s" % hash_count_dist)
print("dh_zero=%d dh_pos=%d zero_steps=%s" % (dh_zero, dh_pos, zero_steps_qids))
print("integrity=%s" % integrity)
print("out=%s" % OUT)
