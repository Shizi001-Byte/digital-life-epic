#!/usr/bin/env python3
# p848 多操作数加法行截断假阳性静态核查
# 上游 p514_run.py EQ 正则只认二元 NUM op NUM = NUM；
# 对 >=3 操作数加法行只取末两项复算，首项被丢，正确步被判错步（假阳性）。
# 本脚本纯本地静态，不加载模型、不调 API。
# 正则只抓宽松数字串/运算符，数值解析放代码侧（PIT-1852）。
import json, os, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p848/p848_multi_op_truncation.json"

NUMSTR = "[\\d,./-]+"
OPS = "[+\\-xX*×÷/]"
ADD = "+"


def nums_in(s):
    out = []
    for tok in re.findall(NUMSTR, s):
        t = tok.replace(",", "")
        if t in ("", "-", ".", "/", "/-", ".-"):
            continue
        try:
            out.append(float(t))
        except ValueError:
            pass
    return out


def close(a, b):
    return abs(a - b) <= 1e-6 + 1e-6 * abs(b)


chains = {}
for line in open(os.path.join(RG, "p514_chains.jsonl")):
    r = json.loads(line)
    chains[r["qid"]] = r

p761 = {}
for line in open(os.path.join(RG, "p761_value_points.jsonl")):
    r = json.loads(line)
    p761[r["qid"]] = r

flagged = {}
add_rows = []
all_eq_lines = 0

for qid in sorted(chains):
    c = chains[qid]
    bd = c["bad_detail"]
    is_flag = bool(bd)
    if is_flag:
        flagged[qid] = bd
    for ln in [x for x in c["text"].splitlines() if x.strip()]:
        if "=" not in ln:
            continue
        all_eq_lines += 1
        left, right = ln.split("=", 1)
        L = nums_in(left)
        R = nums_in(right)
        if len(L) < 3:
            continue
        ops = re.findall(OPS, left)
        if any(o != ADD for o in ops):
            continue  # 只看纯加法多操作数行
        if not R:
            continue
        rval = R[0]
        full = sum(L)
        tail2 = L[-2] + L[-1]
        row = {
            "qid": qid,
            "line": ln.strip(),
            "L": L,
            "R": R,
            "flagged": is_flag,
            "full_sum": full,
            "tail2_sum": tail2,
            "full_ok": close(full, rval),
            "tail2_ok": close(tail2, rval),
        }
        add_rows.append(row)

flagged_detail = []
for qid, bd in flagged.items():
    r761 = p761.get(qid, {})
    rows = [x for x in add_rows if x["qid"] == qid]
    # bad_detail 双层嵌套 [[[算式串, 期望]]]
    flats = []
    for slot in bd:
        for pair in slot:
            flats.append(pair)
    verdict = "other"
    hit = None
    for row in rows:
        if row["full_ok"] and not row["tail2_ok"]:
            verdict = "false_positive_truncated"
            hit = row
            break
    flagged_detail.append({
        "qid": qid,
        "v4_label": r761.get("v4_label"),
        "label": r761.get("label"),
        "model_final": r761.get("model_final"),
        "gold_final": r761.get("gold_final"),
        "bad_detail": flats,
        "add_rows": rows,
        "verdict": verdict,
    })

truncated = [x for x in add_rows if x["full_ok"] and not x["tail2_ok"]]
truncated_flagged = [x for x in truncated if x["flagged"]]
truncated_unflagged = [x for x in truncated if not x["flagged"]]

summary = {
    "questions": len(chains),
    "all_eq_lines": all_eq_lines,
    "multi_add_lines": len(add_rows),
    "multi_add_flagged": len([x for x in add_rows if x["flagged"]]),
    "truncated_fullok_tail2bad": len(truncated),
    "truncated_flagged": len(truncated_flagged),
    "truncated_unflagged": len(truncated_unflagged),
    "flagged_qids": sorted(flagged),
    "verdict_counter": {},
}
for d in flagged_detail:
    summary["verdict_counter"][d["verdict"]] = summary["verdict_counter"].get(d["verdict"], 0) + 1

out = {"summary": summary, "flagged_detail": flagged_detail, "add_rows": add_rows}
with open(OUT, "w") as f:
    json.dump(out, f, ensure_ascii=False, indent=2)

print(json.dumps(summary, ensure_ascii=False, indent=2))
