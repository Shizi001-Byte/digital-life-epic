#!/usr/bin/env python3
# p775 两份账集合对齐审计 + 负控（v2：整链/末行双口径，形态分末行与整链）
# 接景华 1883《量个数不量对象》、1884《守恒量要配集合》。
# 问法从「两边条数相等吗」换成「两边是同一批对象吗」：
#   键集合对齐（无重号/缺键/无键）→ 值集合对齐（token 级，不被子串骗过）→ 形态标签落盘。
# 纯本地静态读取；正文用旧链 text（v4 为重放口径，旧链作位置参照，非同源，已如实标注）。
import json, re, os
from collections import Counter

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
VP = os.path.join(BASE, "p762_value_points.jsonl")
CH = os.path.join(BASE, "p514_chains.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p775/p775_sets_audit.json"

NUM_RE = re.compile(r"\d+(?:\.\d+)?")
FRAC_RE = re.compile(r"\d+\s*/\s*\d+")
FENCE_RE = re.compile(r"```|`print\(|def \w+\(")
CUR_RE = re.compile(r"\$|dollars|cents", re.I)
UNIT_RE = re.compile(r"mph|miles|minutes?|hours?|years?", re.I)
THOUSAND_RE = re.compile(r"\d,\d{3}")
BOXED_RE = re.compile(r"\\boxed\{")

def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

def num_tokens(text):
    clean = text.replace(",", "")
    return [float(m.group(0)) for m in NUM_RE.finditer(clean)]

def last_line(text):
    lines = [x for x in text.split("\n") if x.strip()]
    return lines[-1] if lines else ""

def hit(target, text):
    if target is None:
        return {"substr": None, "token": None}
    clean = text.replace(",", "")
    sub = str(int(round(float(target)))) in clean
    tok = any(abs(v - float(target)) < 1e-9 for v in num_tokens(text))
    return {"substr": sub, "token": tok}

def token_in_body(target, text):
    if target is None:
        return None
    return any(abs(v - float(target)) < 1e-9 for v in num_tokens(text))

def shape_tags(text, tail, method):
    tail_tags = []
    if FRAC_RE.search(tail):
        # 末行除法式（含截断并列等式）；真分数答案另按 method 判
        tail_tags.append("division_in_tail")
    if str(method).startswith("fraction"):
        tail_tags.append("fraction_answer")
    if FENCE_RE.search(tail):
        tail_tags.append("codeblock_residue")
    if CUR_RE.search(tail):
        tail_tags.append("currency")
    if UNIT_RE.search(tail):
        tail_tags.append("unit")
    if THOUSAND_RE.search(tail):
        tail_tags.append("thousand_sep")
    if BOXED_RE.search(tail):
        tail_tags.append("boxed")
    div_in_body = bool(FRAC_RE.search(text))
    return tail_tags, div_in_body

vp_rows = load(VP)
ch_rows = load(CH)
vp_by = {r["qid"]: r for r in vp_rows}
ch_by = {c["qid"]: c for c in ch_rows}

vp_qids = [r["qid"] for r in vp_rows]
ch_qids = [c["qid"] for c in ch_rows]
audit = {
    "vp_count": len(vp_qids), "chain_count": len(ch_qids),
    "vp_dup": [q for q, n in Counter(vp_qids).items() if n > 1],
    "chain_dup": [q for q, n in Counter(ch_qids).items() if n > 1],
    "vp_not_in_chain": sorted(set(vp_qids) - set(ch_qids)),
    "chain_not_in_vp": sorted(set(ch_qids) - set(vp_qids)),
    "per_qid": [], "shape_dist": Counter(), "body_div_expr": 0,
}

for qid in sorted(vp_by):
    r = vp_by[qid]
    c = ch_by.get(qid)
    text = c["text"] if c else ""
    tail = last_line(text)
    tail_tags, div_body = shape_tags(text, tail, r.get("model_final_method"))
    if div_body:
        audit["body_div_expr"] += 1
    for t in tail_tags:
        audit["shape_dist"][t] += 1

    row = {
        "qid": qid, "label": r["label"], "v4_label": r["v4_label"],
        "method": r.get("model_final_method"),
        "mf": r.get("model_final"), "gf": r.get("gold_final"),
        "n_vp": r["n_vp"], "vp_len": len(r["vp"]),
        "n_vp_len_match": r["n_vp"] == len(r["vp"]),
        "tail_shape": tail_tags, "body_div_expr": div_body,
        "mf_hit_body": hit(r.get("model_final"), text),
        "gf_hit_body": hit(r.get("gold_final"), text),
        "mf_hit_tail": hit(r.get("model_final"), tail),
        "gf_hit_tail": hit(r.get("gold_final"), tail),
        "vp_value_body_hit": [
            {"value": v["value"], "token": token_in_body(v["value"], text)} for v in r["vp"]
        ],
    }
    audit["per_qid"].append(row)

# 负控：两条已知子串假命中，末行 token 口径必须红（断言会响）。
# q0 mf=0.0：大数字 195,000/65,000 含子串 0，末行无独立 0；
# q11 gf=15.0：分数分子 155 含子串 15，末行无独立 15（整链中间步出现过 15，整链口径如实记 True）。
neg = []
for qid, val, why in [(0, vp_by[0]["model_final"], "大数字 195,000/65,000 含子串 0"),
                      (11, vp_by[11]["gold_final"], "分数分子 155 含子串 15")]:
    text = ch_by[qid]["text"]; tail = last_line(text)
    body = hit(val, text); tline = hit(val, tail)
    neg.append({"qid": qid, "value": val, "why": why,
                "body": body, "tail": tline,
                "expect_tail_token_red": True,
                "tail_token_red": tline["token"] is False})
audit["negative_control"] = neg
audit["neg_control_all_responded"] = all(n["tail_token_red"] for n in neg)
audit["shape_dist"] = dict(audit["shape_dist"])

with open(OUT, "w", encoding="utf-8") as f:
    json.dump(audit, f, ensure_ascii=False, indent=2)

print("键集合: vp", audit["vp_count"], "链", audit["chain_count"],
      "| vp重号", audit["vp_dup"], "链重号", audit["chain_dup"],
      "| vp有链无", audit["vp_not_in_chain"], "链有vp无", audit["chain_not_in_vp"])
print("n_vp/len 不一致:", [x["qid"] for x in audit["per_qid"] if not x["n_vp_len_match"]] or "无")
print("\n逐条 [整链 s/t | 末行 s/t] mf / gf")
for x in audit["per_qid"]:
    print(f"q{x['qid']:<2} {x['label']:<4} mf={str(x['mf']):<7} gf={str(x['gf']):<7} "
          f"mf[{x['mf_hit_body']['substr']}/{x['mf_hit_body']['token']}|{x['mf_hit_tail']['substr']}/{x['mf_hit_tail']['token']}] "
          f"gf[{x['gf_hit_body']['substr']}/{x['gf_hit_body']['token']}|{x['gf_hit_tail']['substr']}/{x['gf_hit_tail']['token']}] "
          f"{','.join(x['tail_shape'])}")
print("\n末行形态分布:", audit["shape_dist"], "| 整链含除法式:", audit["body_div_expr"])
print("\n负控:", json.dumps(neg, ensure_ascii=False))
print("负控断言全部会响:", audit["neg_control_all_responded"])
