#!/usr/bin/env python3
# p769: method 分层读数 + 链尾复读量化（纯静态，不加载模型，不调 API）
# 输入: p762_value_points.jsonl (v4 干净配对) + p514_chains.jsonl (旧链 text)
# 输出: p769_method_tail.jsonl, 打印分层读数与复读标签
import json, statistics, re, os

BASE = os.path.dirname(os.path.abspath(__file__))
VDIR = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"

vp_rows = [json.loads(l) for l in open(os.path.join(VDIR, "p762_value_points.jsonl")) if l.strip()]
chains = {json.loads(l)["qid"]: json.loads(l) for l in open(os.path.join(VDIR, "p514_chains.jsonl")) if l.strip()}

def chain_med(vps, key):
    vals = [v[key] for v in vps if v.get(key) is not None]
    return statistics.median(vals) if vals else None

def tail_quality(text):
    lines = [x.strip() for x in text.split("\n")]
    nonempty = [x for x in lines if x]
    # 相邻非空行重复
    adj = []
    for i in range(1, len(nonempty)):
        if nonempty[i] == nonempty[i-1]:
            adj.append(i)
    # 行内答案句复读
    inline = []
    for i, x in enumerate(nonempty):
        n = len(re.findall(r"[Aa]nswer is", x))
        if n >= 2:
            inline.append(i)
    # 结尾代码围栏残留
    tail = nonempty[-3:]
    fence_tail = any(x.strip("`").strip() == "" for x in tail) or nonempty[-1] == "```"
    # 判定
    if fence_tail and adj:
        q = "codeblock"
    elif inline or adj:
        q = "tail_repeat"
    else:
        q = "clean"
    return {
        "n_lines": len(nonempty),
        "adj_dup": len(adj),
        "adj_idx": adj,
        "inline_rep": len(inline),
        "inline_idx": inline,
        "fence_tail": fence_tail,
        "quality": q,
    }

# ---------- 1. method 分层读数 ----------
print("=== method 分层（题级中位数；组级再取 median，抗离群）===")
groups = {}
for r in vp_rows:
    if r["vp"] == 0:
        continue
    label = r["label"]  # OK / BAD / UNJ
    m = r["model_final_method"].split(":")[0]  # marked / last-line / fraction
    ent = chain_med(r["vp"], "ent")
    t1 = chain_med(r["vp"], "top1_p")
    dl = chain_med(r["vp"], "digit_lp_mean")
    groups.setdefault((label, m), []).append({"qid": r["qid"], "ent": ent, "t1": t1, "dl": dl})

for (label, m), items in sorted(groups.items()):
    n = len(items)
    def med(key):
        vv = [x[key] for x in items if x[key] is not None]
        return statistics.median(vv) if vv else None
    ent, t1, dl = med("ent"), med("t1"), med("dl")
    def fmt(v): return f"{v:.4f}" if v is not None else "  -  "
    qids = [x["qid"] for x in items]
    print(f"{label:4s} {m:10s} n={n} ent={fmt(ent)} t1={fmt(t1)} dl={fmt(dl)} q={qids}")

# ---------- 2. 链尾复读量化 ----------
print("\n=== 链尾复读量化（p514_chains text）===")
out = []
for qid, ch in chains.items():
    q = tail_quality(ch["text"])
    q["qid"] = qid
    out.append(q)
for q in sorted(out, key=lambda x: x["qid"]):
    print(f"q{q['qid']:2d} lines={q['n_lines']:3d} adj={q['adj_dup']} inline={q['inline_rep']} fence={q['fence_tail']} -> {q['quality']}")

# 落盘
with open(os.path.join(BASE, "p769_method_tail.jsonl"), "w") as f:
    for q in sorted(out, key=lambda x: x["qid"]):
        f.write(json.dumps(q, ensure_ascii=False) + "\n")

# 汇总
from collections import Counter
qc = Counter(q["quality"] for q in out)
print("\n复读标签汇总:", dict(qc))
