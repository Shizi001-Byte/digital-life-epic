# p827 数差三分普查 + 已采题索引程序化查重
# 接景华 1935 判据 955（数字差先三分：真数差/脱字缺席/非数字混入，各判各法）
# 接 956（索引必须程序化查重，不靠记性；查重断言会炸才拦得住下一次）
# 接 957（局部崩坏不外推，与 826 断链分行归属同构，本轮只做互证记录不新做实验）
# 纯本地静态：不调 API、不加载模型。
# 输入：p761_value_points.jsonl（标签/gold/model_final/method/vp）、p826 json（断链归属）、p826_collected_index.jsonl
# 口径坑：top1_is_digit 多为 false（PIT-1766），数字倾向以 digit_lp_mean 为准；非数字混入档在现有采集口径下观测不到，挂起，不报零混入当成不存在。

import json, re, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
P826 = "/home/user/Doubao/chats/38439031943973378/p826"
OUT = "/home/user/Doubao/chats/38439031943973378/p827"

NUM = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")

def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)

def norm_q(s):
    return re.sub(r"\s+", " ", s.strip().lower()) if s else ""

rows = []
for line in open(os.path.join(BASE, "p761_value_points.jsonl")):
    rows.append(json.loads(line))

# 826 断链归属
chain = json.load(open(os.path.join(P826, "p826_chain_form_qlevel.json")))
break_ok = set(chain["chain_break"]["ok"])
break_bad = set(chain["chain_break"]["bad"])
clean_ok = set(chain["clean"]["ok"])
clean_bad = set(chain["clean"]["bad"])

def break_class(qid):
    if qid in break_ok or qid in break_bad:
        return "mid_chain_break"
    if qid in clean_ok or qid in clean_bad:
        return "clean"
    return "unclassified"

tri = {"equal": [], "true_diff": [], "absent": [], "nonnumeric": []}
per_q = []
vp_digit_flag = {"top1_is_digit_true": 0, "top1_is_digit_false": 0, "note": "字段口径不可靠，见 PIT-1766"}

for d in rows:
    qid = d["qid"]
    g, mf = d["gold_final"], d["model_final"]
    if g is None or mf is None:
        cls = "absent"
    elif not (is_num(g) and is_num(mf)):
        cls = "nonnumeric"
    elif abs(g - mf) > 1e-6:
        cls = "true_diff"
    else:
        cls = "equal"
    tri[cls].append(qid)
    vps = d.get("vp", [])
    for v in vps:
        if v.get("top1_is_digit"):
            vp_digit_flag["top1_is_digit_true"] += 1
        else:
            vp_digit_flag["top1_is_digit_false"] += 1
    per_q.append({
        "qid": qid,
        "label": d["label"],
        "v4_label": d["v4_label"],
        "gold": g, "model_final": mf, "method": d["model_final_method"],
        "class": cls,
        "break_class": break_class(qid),
        "n_vp": len(vps),
        "flip": qid in (14, 19),
    })

# 真数差 × 断链归属交叉
diff_cross = {}
for q in per_q:
    if q["class"] == "true_diff":
        diff_cross.setdefault(q["break_class"], []).append(q["qid"])

# 索引程序化查重
idx = [json.loads(l) for l in open(os.path.join(P826, "p826_collected_index.jsonl")) if l.strip()]
seen_raw, seen_norm = {}, {}
dup_raw, dup_norm = [], []
for r in idx:
    q = r["question"]
    if q in seen_raw:
        dup_raw.append((seen_raw[q], r["qid"], q[:60]))
    else:
        seen_raw[q] = r["qid"]
    nq = norm_q(q)
    if nq in seen_norm:
        dup_norm.append((seen_norm[nq], r["qid"], q[:60]))
    else:
        seen_norm[nq] = r["qid"]

report = {
    "n": len(rows),
    "tripartite": {k: v for k, v in tri.items()},
    "counts": {k: len(v) for k, v in tri.items()},
    "true_diff_x_break": diff_cross,
    "per_q": per_q,
    "vp_digit_flag": vp_digit_flag,
    "index": {
        "n_index": len(idx),
        "dup_raw": dup_raw,
        "dup_norm": dup_norm,
        "assert_no_dup_raw": len(dup_raw) == 0,
        "assert_no_dup_norm": len(dup_norm) == 0,
        "note": "仅原始文本与空白归一化查重；数字变形/单位换算/同义改写未归一化，挂起",
    },
    "boundary": [
        "20 题同源 v4 旧链重放，顺序截断+前置形态筛选，不下因果",
        "非数字混入档现有口径观测不到（vp 正则提取本就是数字串，top1_is_digit 不可靠），挂起待 raw logits",
        "q14/q19 标签翻转，末值差不归因，只记可校不稳",
    ],
}

with open(os.path.join(OUT, "p827_tripartite.json"), "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("counts:", report["counts"])
print("true_diff:", tri["true_diff"])
print("absent:", tri["absent"])
print("nonnumeric:", tri["nonnumeric"])
print("true_diff_x_break:", diff_cross)
print("dup_raw:", dup_raw, "dup_norm:", dup_norm)
print("vp_flag:", vp_digit_flag)
