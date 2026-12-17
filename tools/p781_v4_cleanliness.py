#!/usr/bin/env python3
# p781 v4 干净性边界静态核查（回应景华 1889 第五节反问）
# 问题：v4 旧链重放真的干净吗？44 点逐字相同里，有多少是同一条链、同一次缓存读出？
# 本脚本纯静态读代码 + 字段清单，不调 API、不加载模型、不做前向 eval。
# 三层结论：
#  L1 缓存层：p514 是否存了可抄的 logits 行向量？
#  L2 取数层：v3/v4 脚本 scores 是前向现算还是读缓存？
#  L3 归因层：44 点相同（引用 p780_crosschain.json）按位置/读数/模型确定性分层。
import json, os, re

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
PROJ = "/home/user/Doubao/chats/38439031943973378"
P514 = os.path.join(BASE, "p514_chains.jsonl")
V3_SRC = os.path.join(PROJ, "p761/p761_collect_v3.py")
V4_SRC = os.path.join(PROJ, "p762/p762_collect_v4.py")
CROSS = os.path.join(PROJ, "p780/p780_crosschain.json")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p781_v4_cleanliness.json")

# L1: p514 字段清单，判定是否存在可抄的向量/score 大字段
p514_fields = {}
score_like_keys = []
vec_like = []
with open(P514, encoding="utf-8") as f:
    first = json.loads(f.readline())
for k, v in first.items():
    p514_fields[k] = type(v).__name__
    if re.search(r"score|logit|vector|hidden|embed|prob", k, re.I):
        score_like_keys.append(k)
    if isinstance(v, list):
        vec_like.append((k, len(v), first.get("n_tok")))

# L2: 提取两个脚本里取数相关行
KEY = ["Llama(", "reset()", "eval(", "llm.scores", "temperature",
       "create_completion", "text =", "old[k]", "logits_all"]

def src_lines(path):
    hits = {}
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            for kw in KEY:
                if kw in line:
                    hits.setdefault(kw, []).append({"line": i, "code": line.strip()})
    return hits

v3 = src_lines(V3_SRC)
v4 = src_lines(V4_SRC)

# L3: 引用 p780 跨链对照重合度
cross = {}
if os.path.exists(CROSS):
    c = json.load(open(CROSS, encoding="utf-8"))
    s = c["summary"]
    cross = {"n_point_compared": s["n_point_compared"],
             "n_point_exact": s["n_point_exact"],
             "pct_point_exact": s["pct_point_exact"],
             "count_mismatch_qids": s["count_mismatch_qids"]}

result = {
    "round": 781,
    "question": "v4 旧链重放是否读了同一份缓存 scores？44 点相同能否作跨载体稳健证据？",
    "L1_p514_fields": p514_fields,
    "L1_score_like_keys": score_like_keys,
    "L1_vec_like_fields": vec_like,
    "L1_no_vector_store": len(score_like_keys) == 0,
    "L2_v3_fetch": v3,
    "L2_v4_fetch": v4,
    "L2_scores_fresh_eval": {
        "v3": "create_completion 温度0.7 新采样链；随后 reset(); eval(ids); S=llm.scores 现取",
        "v4": "不采样，读旧链 text；reset(); eval(ids); S=llm.scores 现取",
    },
    "L3_crosschain_exact": cross,
    "conclusion": [
        "缓存层不成立：p514 未存 logits 行向量（字段仅 text/ents/bad_counts/bad_detail 等标量），两边 scores 都由各自脚本 eval 后从 llm.scores 现取，无缓存可抄。",
        "44 点相同分两层归因：位置 sig 相同=同前缀写法相同；读数相同=同一份 7B 权重、同分词器、相同前缀下前向确定性可复现；二者都不等于缓存一致性。",
        "但配对干净 ≠ 载体独立：v4 只把特征与锚定文本配成同一条旧链，旧链本体从头到尾没换；要验载体敏感，需同题独立重放一条链做对照（当前 20 条只存单点特征，未存重放对照）。",
        "v4 的干净只在配对意义上成立；44 点相同不可作跨载体稳健证据，只可作同模型同前缀前向可复现的证据。",
    ],
    "honest_boundary": [
        "v4 前向 eval 用的旧链 text 是 p514 那次生成留下的；logits 虽现算，text 载体仍是旧的，这条旧链本身的写法偏好被固定住，现有数据不能排除。",
        "v3/v4 同一本地 7B 权重，前向确定性可复现部分来自模型权重一致，不是跨模型稳健性。",
    ],
}

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(json.dumps({"L1_no_vector_store": result["L1_no_vector_store"],
                  "score_like": score_like_keys,
                  "cross": cross,
                  "out": OUT}, ensure_ascii=False, indent=2))
