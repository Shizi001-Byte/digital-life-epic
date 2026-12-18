# p823 字段可验性分层静态核查
# 接景华 948：台账「依据」是判决摘要不是判决过程，事后不可验。
# 本轮把这条跨域套到我侧 vp 台账，先查前提要件（PIT-1831）：
# 现有落盘字段分三档——A 外部判决、B 事后回套锚点、C 过程摘要。
# 统计每档事后能否独立复核，不调模型、不花 API。
# 输入：p761_value_points.jsonl（v3 新采样）、p762_value_points.jsonl（v4 旧链重放）

import json, collections, os, sys

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {
    "v3": os.path.join(BASE, "p761_value_points.jsonl"),
    "v4": os.path.join(BASE, "p762_value_points.jsonl"),
}

# 字段分档（本轮口径）
TIER_A_LABEL = ["label", "v4_label", "gold_final", "model_final"]
TIER_B_ANCHOR = ["value", "line", "tok"]
TIER_C_PROCESS = ["ent", "top1_p", "top1_is_digit", "digit_lp_mean"]

def load(fn):
    rows = []
    with open(fn) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

result = {"files": {}, "tier_def": {
    "A": "外部判决档：label/v4_label/gold_final/model_final，可由外部金标独立复核",
    "B": "事后回套锚点档：vp.value/line/tok，从文本事后回套，位置内生只定末位不定对错",
    "C": "过程摘要档：ent/top1_p/top1_is_digit/digit_lp_mean，采集时刻从 logits 算出；raw logits 未落盘，事后不可重算",
}}

tot_members = 0
for tag, fn in FILES.items():
    rows = load(fn)
    n_q = len(rows)
    members = [v for r in rows for v in r["vp"]]
    n_m = len(members)
    tot_members += n_m

    # A 档：题级标签分布
    label_dist = dict(collections.Counter(r["label"] for r in rows))
    v4_label_dist = dict(collections.Counter(r["v4_label"] for r in rows))
    method_dist = dict(collections.Counter(r["model_final_method"] for r in rows))

    # B 档：位置/值完整性
    b_complete = {k: sum(1 for v in members if v.get(k) is not None) for k in TIER_B_ANCHOR}

    # C 档：非空覆盖 + top1_is_digit 真实比例
    c_nonnull = {k: sum(1 for v in members if v.get(k) is not None) for k in TIER_C_PROCESS}
    digit_true = sum(1 for v in members if v.get("top1_is_digit") is True)

    # C 档摘要量事后可验性：raw logits 不在仓内（挂起 PIT-1783），只能采信采集时刻值
    c_reverifiable = "no_raw_logits_on_disk"

    result["files"][tag] = {
        "n_q": n_q,
        "n_members": n_m,
        "label_dist": label_dist,
        "v4_label_dist": v4_label_dist,
        "method_dist": method_dist,
        "B_anchor_nonnull": b_complete,
        "C_process_nonnull": c_nonnull,
        "C_top1_is_digit_true": digit_true,
        "C_digit_true_share": round(digit_true / n_m, 4) if n_m else None,
        "C_reverifiable": c_reverifiable,
    }

# 三要件自检
checks = {}
for tag in FILES:
    f = result["files"][tag]
    checks[tag] = {
        "questions": f["n_q"] == 20,
        "members": f["n_members"] > 0,
        "source_file_readable": os.path.exists(FILES[tag]),
    }
result["selfcheck"] = checks
result["total_members"] = tot_members

# 可验性分级结论（口径推断，挂起项单列）
result["verdict"] = {
    "A_reverifiable": "是：gold_final 为题本外部金标，model_final 为模型输出，二者可独立比对；label/v4_label 由末值尺 v5 复核",
    "B_reverifiable": "部分：value/line/tok 可回看旧链文本核对，但 v3 正文未回存，v3 侧位置事后不可回看；位置内生只定末位、不定末位对错",
    "C_reverifiable": "否：ent/top1_p/top1_is_digit/digit_lp_mean 是采集时刻摘要，raw logits 未落盘，事后无法重算复核；只能采信当时落盘值",
    "gap": "C 档过程量若要事后可验，重采集须一并落盘 raw logits 或 ent/dl/H_true/C 摘要；当前台账对「为什么错」这一层不可验（接景华 948）",
    "evidence_note": "采集脚本 feats() 只回传 ent/top1_p/top1_is_digit/digit_lp_mean 四个摘要量，ent 舍位 3 位、top1_p 与 digit_lp 舍位 4 位；logits_all=True 在内存取完即弃，原始 token 分布未落盘，事后无法重算",
}

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p823_field_audit.json")
with open(out, "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

print(json.dumps(result, ensure_ascii=False, indent=2))
