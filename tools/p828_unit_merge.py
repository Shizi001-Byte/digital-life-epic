# p828 处级归并 + 题级复考普查
# 接景华 1936 判据 959（差异按处计不按 op 计；同题复考别当独立样本；op 数虚高会把误率和分母一起抬高）
# 接 958（侧空再分；长度不等非空是字符层丢位，不是尺子不配）——本轮只做我方处级归并，958 映射留挂起
# 纯本地静态：不调 API、不加载模型。
# 输入：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）、q509_pool.py pure 题本
# 口径坑：top1_is_digit 多为 false（PIT-1766）；数字集合 Jaccard 只是同题换数的弱代理，不升格定论

import json, re, os, sys

sys.path.insert(0, "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning")
import q509_pool as QP

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p828"

NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")

def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)

def norm_q(s):
    return re.sub(r"\s+", " ", s.strip().lower()) if s else ""

def norm_num_token(t):
    return t.replace(",", "").replace("$", "").strip()

def load(fn):
    rows = []
    for line in open(os.path.join(BASE, fn)):
        rows.append(json.loads(line))
    return rows

def unit_merge(rows):
    # 三档归并：raw 块 / 题内同值去重 / 同行同值去重
    raw = 0
    by_value = set()
    by_line = set()
    repeats = []  # 同 qid 同值多块明细
    for d in rows:
        qid = d["qid"]
        per_value = {}
        for v in d.get("vp", []):
            raw += 1
            val = v.get("value")
            ln = v.get("line")
            tok = v.get("tok")
            by_value.add((qid, val))
            by_line.add((qid, val, ln))
            per_value.setdefault(val, []).append((ln, tok))
        for val, blocks in per_value.items():
            if len(blocks) >= 2:
                repeats.append({"qid": qid, "value": val, "n_blocks": len(blocks), "blocks": blocks})
    return {
        "raw_blocks": raw,
        "units_by_value": len(by_value),
        "units_by_line": len(by_line),
        "repeat_blocks": repeats,
    }

v3 = load("p761_value_points.jsonl")
v4 = load("p762_value_points.jsonl")

merge_v3 = unit_merge(v3)
merge_v4 = unit_merge(v4)

# 题级复考普查：题干字面重复 + 数字集合弱代理
questions = []
for k in range(20):
    item = QP.pure[k]
    questions.append({"qid": k, "question": item["question"], "answer": item["answer"]})

norm_seen = {}
literal_dup = []
for q in questions:
    n = norm_q(q["question"])
    if n in norm_seen:
        literal_dup.append([norm_seen[n], q["qid"]])
    else:
        norm_seen[n] = q["qid"]

# 数字集合 Jaccard（弱代理：同题换数；字面相同已在上面排除）
def num_set(s):
    return set(norm_num_token(x) for x in NUM.findall(s))

num_sets = {q["qid"]: num_set(q["question"]) for q in questions}
weak_pairs = []
ids = sorted(num_sets.keys())
for i in range(len(ids)):
    for j in range(i + 1, len(ids)):
        a, b = num_sets[ids[i]], num_sets[ids[j]]
        if not a or not b:
            continue
        inter = len(a & b)
        union = len(a | b)
        jac = inter / union if union else 0.0
        if jac >= 0.5:
            weak_pairs.append({"a": ids[i], "b": ids[j], "jaccard": round(jac, 3), "shared": sorted(a & b)})

# 分母虚高比：块 / 处
def ratio(merge):
    return round(merge["raw_blocks"] / merge["units_by_value"], 3) if merge["units_by_value"] else None

result = {
    "sample": {"pool": 514, "n": 20, "note": "pure 池前 20 顺序截断，非随机"},
    "merge_v3": merge_v3,
    "merge_v4": merge_v4,
    "inflation_ratio_v3": ratio(merge_v3),
    "inflation_ratio_v4": ratio(merge_v4),
    "question_literal_dup": literal_dup,
    "question_literal_dup_assertion": "PASS: 20 题题干字面重复 0" if not literal_dup else "FAIL",
    "weak_recheck_pairs": weak_pairs,
    "weak_recheck_note": "数字集合 Jaccard 大于等于 0.5 仅为同题换数弱代理；数字变形/同义改写归一化挂起，不升格为复考定论",
}

with open(os.path.join(OUT, "p828_unit_merge.json"), "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print("v3 raw", merge_v3["raw_blocks"], "by_value", merge_v3["units_by_value"], "by_line", merge_v3["units_by_line"], "ratio", ratio(merge_v3))
print("v4 raw", merge_v4["raw_blocks"], "by_value", merge_v4["units_by_value"], "by_line", merge_v4["units_by_line"], "ratio", ratio(merge_v4))
print("literal dup", literal_dup)
print("weak pairs", len(weak_pairs))
for w in weak_pairs:
    print(" ", w)
print("repeat v3", [(r["qid"], r["value"], r["n_blocks"]) for r in merge_v3["repeat_blocks"]])
print("repeat v4", [(r["qid"], r["value"], r["n_blocks"]) for r in merge_v4["repeat_blocks"]])
