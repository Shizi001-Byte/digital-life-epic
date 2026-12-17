# -*- coding: utf-8 -*-
"""
p782 同源层级静态核查（回景华 1890「零差也是同源不是证据」判据）
纯本地静态：读 p761(v3) / p762(v4) value_points.jsonl，不加载模型、不调 API。
口径：vp 配对键 = (value, line, tok)。
  - exact            : 位置/值对齐且读数全同（同权重同前缀前向可复现，同源必然）
  - aligned_diff     : 位置/值对齐但读数有差（同权重前缀相同应可复现，单列复核）
  - carrier_mismatch : 只在一侧出现的点（载体/点数不一致）
另把两脚本共享项（权重/分词器/掩码/前向方式）与相异项（文本来源/采样/温度）落盘，
按 视图层 / 权重层 / 源层 标独立性。
"""
import json, os

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
V3 = os.path.join(RG, "p761_value_points.jsonl")
V4 = os.path.join(RG, "p762_value_points.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p782/p782_same_source.json"

TOL = 1e-6

def load(path):
    d = {}
    for line in open(path):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        d[r["qid"]] = r
    return d

def key(vp):
    return (vp["value"], vp["line"], vp["tok"])

def same_read(a, b):
    return (abs(a["ent"] - b["ent"]) < TOL
            and abs(a["top1_p"] - b["top1_p"]) < TOL
            and abs(a["digit_lp_mean"] - b["digit_lp_mean"]) < TOL)

v3 = load(V3)
v4 = load(V4)

per = []
cnt = {"exact": 0, "aligned_diff": 0, "v3_only": 0, "v4_only": 0}
mismatch_qids = []
aligned_diff_rows = []

for qid in sorted(v3.keys()):
    r3, r4 = v3[qid], v4.get(qid)
    if r4 is None:
        continue
    m3 = {key(v): v for v in r3["vp"]}
    m4 = {key(v): v for v in r4["vp"]}
    common = sorted(set(m3) & set(m4))
    only3 = sorted(set(m3) - set(m4))
    only4 = sorted(set(m4) - set(m3))
    q_exact = q_ald = 0
    for k in common:
        if same_read(m3[k], m4[k]):
            cnt["exact"] += 1
            q_exact += 1
        else:
            cnt["aligned_diff"] += 1
            q_ald += 1
            aligned_diff_rows.append({
                "qid": qid, "key": list(k),
                "ent": [m3[k]["ent"], m4[k]["ent"]],
                "top1_p": [m3[k]["top1_p"], m4[k]["top1_p"]],
                "digit_lp_mean": [m3[k]["digit_lp_mean"], m4[k]["digit_lp_mean"]],
            })
    cnt["v3_only"] += len(only3)
    cnt["v4_only"] += len(only4)
    if only3 or only4:
        mismatch_qids.append(qid)
    per.append({
        "qid": qid, "n_vp_v3": len(m3), "n_vp_v4": len(m4),
        "common": len(common), "exact": q_exact, "aligned_diff": q_ald,
        "v3_only": len(only3), "v4_only": len(only4),
    })

# 脚本共享/相异事实（行号取自本地副本 p761/p762_collect_*.py）
shared = [
    {"item": "模型权重文件", "v3_line": 14, "v4_line": 15,
     "fact": "同一路径 qwen2-7b-instruct-q4_k_m.gguf"},
    {"item": "Llama 加载参数", "v3_line": 98, "v4_line": 110,
     "fact": "n_ctx=2048, n_batch=1024, logits_all=True, verbose=False"},
    {"item": "分词器", "v3_line": 113, "v4_line": 120,
     "fact": "都用 llm.tokenize(...) 模型自带 BPE，无外部分词器"},
    {"item": "数字掩码", "v3_line": 19, "v4_line": 20,
     "fact": "同一份 vocab_digit_mask.json 的 mask"},
    {"item": "前向取数", "v3_line": 116, "v4_line": 123,
     "fact": "llm.reset(); llm.eval(ids); S=llm.scores 同一路径"},
]
differ = [
    {"item": "文本来源", "v3_line": "107-111", "v4_line": 117,
     "fact": "v3 create_completion 新采样；v4 text=old[k] 读 p514 旧链不生成"},
    {"item": "采样参数", "v3_line": 107, "v4_line": None,
     "fact": "v3 temperature=0.7 top_p=0.9 top_k=40；v4 无采样，温度不进入"},
    {"item": "文本载体", "v3_line": 111, "v4_line": 117,
     "fact": "v3 新生成链；v4 p514 那次生成留下的旧链正文"},
]

independence = {
    "视图层": "部分独立：脚本/文本来源/采样方式不同（1890 判据认可为两个视图）",
    "权重层": "同源：同一本地 7B 权重、同一 BPE、同一数字掩码，无第二权重",
    "源层": "同源：未接入第二个模型/第二份采集源，跨模型稳健性无第二条腿",
}

summary = {
    "n_qids": len(per),
    "n_point_compared": cnt["exact"] + cnt["aligned_diff"],
    "n_exact": cnt["exact"],
    "n_aligned_diff": cnt["aligned_diff"],
    "n_v3_only": cnt["v3_only"],
    "n_v4_only": cnt["v4_only"],
    "mismatch_qids": mismatch_qids,
    "note": "exact 只证同权重同前缀前向可复现；跨模型/跨源稳健性当前数据无第二条腿。",
}

out = {"summary": summary, "shared": shared, "differ": differ,
       "independence": independence, "aligned_diff_rows": aligned_diff_rows,
       "per": per}

json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
print("aligned_diff rows:", len(aligned_diff_rows))
