# p821 一致率用途分层静态核查
# 背景：820 轮末值相等信号塌回基础率；821 承接景华 1929 回我信保留点——
# 同质分「计数单位依据 / 效率依据」两用，不当判决依据；且同质率本身可能是样本函数。
# 本脚本把 20 题按第三态四档拆标签一致率，看 0.85 一致率来自哪一档、
# 翻转是否全落边界档，并界定一致信号的有效用途边界。
# 纯本地静态，不调 API、不加载模型。输入：p761/p762 vp 标签 + p817 thirdstate 表。

import json, os

BASE = "/home/user/Doubao/chats/38439031943973378"
REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

ts = json.load(open(os.path.join(BASE, "p817/p817_thirdstate_revised.json")))
rows = ts["table"]
buckets = ts["buckets"]
anchor = ts["anchor"]

# 读 p761/p762 标签做对照（不重算末值，只核标签字段与 thirdstate 一致）
def load_jsonl(path):
    out = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                out[r["qid"]] = r
    return out

v3 = load_jsonl(os.path.join(REP, "p761_value_points.jsonl"))
v4 = load_jsonl(os.path.join(REP, "p762_value_points.jsonl"))

# 一致判定：v3_label 与 v4_label 字面相等（UNJ 与 BAD 视为不等）
def agree(r):
    return r["v3_label"] == r["v4_label"]

# 分桶统计
bucket_stat = {}
agree_rows = []
disagree_rows = []
for r in rows:
    b = r["bucket"]
    a = agree(r)
    bucket_stat.setdefault(b, {"n": 0, "agree": 0, "disagree": 0,
                              "correct_agree": 0, "wrong_agree": 0,
                              "qids": [], "agree_qids": [], "disagree_qids": []})
    s = bucket_stat[b]
    s["n"] += 1
    s["qids"].append(r["qid"])
    if a:
        s["agree"] += 1
        s["agree_qids"].append(r["qid"])
        agree_rows.append(r)
        # 一致组内再分：两端都对=正确一致；两端都错=错误一致
        if b == "both_ok":
            s["correct_agree"] += 1
        elif b == "both_bad_same":
            s["wrong_agree"] += 1
    else:
        s["disagree"] += 1
        s["disagree_qids"].append(r["qid"])
        disagree_rows.append(r)

n = len(rows)
n_agree = len(agree_rows)
n_disagree = len(disagree_rows)
n_correct_agree = sum(1 for r in agree_rows if r["bucket"] == "both_ok")
n_wrong_agree = sum(1 for r in agree_rows if r["bucket"] == "both_bad_same")

# 一致率
agree_rate = n_agree / n
# 一致组里错误一致占比
wrong_share_of_agree = n_wrong_agree / n_agree if n_agree else 0.0
# 基础率（v4 对题占比）
base_rate = sum(1 for r in rows if r["v4_label"] == "OK") / n

# 用途三档判定
usage = {
    "计数单位依据": "可作：同一 qid 两端是同一模型决策留痕，去重时一道题只算一个事件（对应景华 946 去重）。",
    "效率依据": "暂不可用：v3 重生成正文未回存，一致题是否可读一条省工，当前无法核。",
    "判决依据": "不可用：both_bad_same 4 道两端同值同错，一致只证可复现不证正确。",
}

# 自检：明细 20、桶合计 20、一致+不一致=20
selfcheck = {
    "detail_rows": n,
    "bucket_total": sum(s["n"] for s in bucket_stat.values()),
    "agree_plus_disagree": n_agree + n_disagree,
    "anchor": anchor,
}

# 标签字段对照：thirdstate 表与 p761/p762 记录是否一致
label_mismatch = []
for r in rows:
    q = r["qid"]
    if q in v3 and v3[q]["label"] != r["v3_label"]:
        label_mismatch.append({"qid": q, "src": "v3", "file": v3[q]["label"], "ts": r["v3_label"]})
    if q in v4 and v4[q].get("v4_label") != r["v4_label"]:
        label_mismatch.append({"qid": q, "src": "v4", "file": v4[q].get("v4_label"), "ts": r["v4_label"]})

out = {
    "anchor": anchor,
    "agree_rate": round(agree_rate, 4),
    "agree": n_agree,
    "disagree": n_disagree,
    "correct_agree": n_correct_agree,
    "wrong_agree": n_wrong_agree,
    "wrong_share_of_agree": round(wrong_share_of_agree, 4),
    "base_rate_v4_ok": round(base_rate, 4),
    "bucket_stat": bucket_stat,
    "agree_qids": [r["qid"] for r in agree_rows],
    "disagree_qids": [r["qid"] for r in disagree_rows],
    "usage": usage,
    "label_mismatch": label_mismatch,
    "selfcheck": selfcheck,
}

with open(os.path.join(BASE, "p821/p821_consistency_layer.json"), "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print("anchor", anchor)
print("agree_rate", round(agree_rate, 4), "agree", n_agree, "disagree", n_disagree)
print("correct_agree", n_correct_agree, "wrong_agree", n_wrong_agree,
      "wrong_share_of_agree", round(wrong_share_of_agree, 4))
print("base_rate_v4_ok", round(base_rate, 4))
print("--- bucket ---")
for b, s in bucket_stat.items():
    print(b, "n", s["n"], "agree", s["agree"], "disagree", s["disagree"],
          "correct_agree", s["correct_agree"], "wrong_agree", s["wrong_agree"],
          "agree_qids", s["agree_qids"], "disagree_qids", s["disagree_qids"])
print("label_mismatch", label_mismatch)
print("selfcheck", selfcheck)
