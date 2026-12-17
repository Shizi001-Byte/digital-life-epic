#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p778 单项落点自查（接景华 1886「闭合不是证据、每项自己站不站得住」）
对 p762_value_points.jsonl 每条 vp 逐项回查 p514_chains.jsonl 旧链 text：
  A. line 是否越界（1-indexed，line=1..n_lines）
  B. value 能否在目标行抠出（去 $ 逗号分号；不在则查前后一行）
  C. 同一行是否挂了多个 vp（重叠候选，归属存疑）
  D. 退化复读行（整行重复 >=2 次）单列
  E. tok 是 BPE 位置，本机无分词器，一律标「tok 未复核」，不臆断
不花 API、不加载 7B。输出 p778_vp_selfcheck.json。
"""
import json, re, os, collections

BASE = os.path.dirname(os.path.abspath(__file__))
REPORT = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(REPORT, "p514_chains.jsonl")
VPS = os.path.join(REPORT, "p762_value_points.jsonl")
OUT = os.path.join(BASE, "p778_vp_selfcheck.json")

def row_nums(s):
    s = s.replace("$", "").replace(",", "").replace(";", "")
    return set(re.findall(r"\d+(?:\.\d+)?", s))

def norm(v):
    if v is None: return None
    return round(float(v), 6)

chains = {}
for line in open(CHAINS):
    d = json.loads(line)
    chains[d["qid"]] = d

records = []
agg = collections.Counter()

for line in open(VPS):
    rec = json.loads(line)
    qid = rec["qid"]
    ch = chains.get(qid)
    if not ch:
        records.append({"qid": qid, "error": "chain missing"})
        agg["chain_missing"] += 1
        continue
    lines = ch["text"].split("\n")
    n_lines = len(lines)
    # 退化复读：整行重复次数
    row_count = collections.Counter(l.strip() for l in lines if l.strip())
    repeated_rows = {r: c for r, c in row_count.items() if c >= 2}
    vps = rec.get("vp", [])
    per_vp = []
    # 同行归属统计
    # 采集脚本 p762_collect_v4.py 第137行：line=li+1（1-indexed）
    by_line = collections.defaultdict(list)
    for vp in vps:
        by_line[vp["line"]].append(vp["value"])
    for vp in vps:
        L = vp["line"]; val = norm(vp["value"])
        flags = []
        # A. 越界（1-indexed，line=1..n_lines）
        if L < 1 or L > n_lines:
            flags.append("LINE_OOB")
        # B. value 在目标行（1-indexed）
        tgt = lines[L - 1] if 1 <= L <= n_lines else ""
        nums_here = row_nums(tgt)
        val_in_here = any(norm(x) == val for x in nums_here)
        if not val_in_here:
            # 前后一行
            neigh = []
            for k in (L - 1, L + 1):
                if 1 <= k <= n_lines:
                    neigh += list(row_nums(lines[k - 1]))
            val_in_neigh = any(norm(x) == val for x in neigh)
            if val_in_neigh:
                flags.append("VALUE_IN_NEIGHBOR")
            else:
                flags.append("VALUE_NOT_FOUND")
        # C. 同行多 vp
        if len(by_line[L]) > 1:
            flags.append("MULTI_VP_SAME_ROW")
        # D. 退化复读行
        if tgt.strip() in repeated_rows:
            flags.append("REPEATED_ROW")
        # E. tok 未复核
        flags.append("TOK_UNCHECKED")
        per_vp.append({
            "value": val, "line": L, "tok": vp.get("tok"),
            "flags": flags,
            "row_nums": sorted(nums_here),
        })
        for f in flags:
            agg[f] += 1
    records.append({
        "qid": qid, "label": rec.get("label"), "v4_label": rec.get("v4_label"),
        "n_lines": n_lines, "n_vp": len(vps),
        "repeated_rows": len(repeated_rows),
        "per_vp": per_vp,
    })

summary = {
    "n_records": len(records),
    "flag_counts": dict(agg),
    "note": "line=1-indexed（采集脚本 li+1）；value 抠取自行内去$逗号后的数字集合；"
            "tok=BPE位置无分词器未复核。第一轮自查曾误按0-indexed判越界，已纠正。",
}
json.dump({"summary": summary, "records": records},
          open(OUT, "w"), ensure_ascii=False, indent=1)

# 打印要点
print("=== 自查汇总 ===")
print(json.dumps(summary, ensure_ascii=False, indent=1))
print("\n=== 有硬缺口的 vp ===")
for r in records:
    for vp in r.get("per_vp", []):
        hard = [f for f in vp["flags"] if f in ("LINE_OOB", "VALUE_NOT_FOUND", "VALUE_IN_NEIGHBOR", "MULTI_VP_SAME_ROW", "REPEATED_ROW")]
        if hard:
            print(f"q{r['qid']:>2} v={vp['value']} line={vp['line']} {hard}")
