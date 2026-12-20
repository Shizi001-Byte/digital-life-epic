# p854 marked 末候选位置稳健性静态核查
# 背景：model_final 的 marked 路径在 norm_final 折叠后的整链上跑四个标记正则，findall 取 ms[-1]。
# 本轮核查：13 道 marked，末候选在 cleaned 文本里的归一化位置（近尾=安全，近中=误取风险），
# 以及 raw 文本上标记是否多次出现（歧义标记）。chain_hit 行号/形态直接读落盘 vp，不复刻 CHAIN 围栏。
# 纯本地静态，不加载模型，不花 API。
import os, sys, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p854_marked_last_candidate.json")

chains = {json.loads(l)["qid"]: json.loads(l) for l in open(os.path.join(RG, "p514_chains.jsonl"))}
p762 = {json.loads(l)["qid"]: json.loads(l) for l in open(os.path.join(RG, "p762_value_points.jsonl"))}


def latex_clean(s):
    s = s.replace("\\times", "*").replace("\\cdot", "*").replace("\\div", "/")
    s = s.replace("×", "*").replace("÷", "/")
    for _ in range(4):
        s2 = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"(\1)/(\2)", s)
        if s2 == s:
            break
        s = s2
    s = re.sub(r"\\text\s*\{[^{}]*\}", " ", s)
    s = re.sub(r"\\boxed\s*\{([^{}]*)\}", r" \1 ", s)
    s = s.replace("\\$", "$").replace("\\%", "%")
    s = re.sub(r"\\\[|\\\]|\\\(|\\\)", " ", s)
    s = re.sub(r"\\[a-zA-Z]+", " ", s)
    return s


def norm_final(s):
    s = latex_clean(s).replace("$", " ").replace("{", " ").replace("}", " ").replace(",", " ")
    return re.sub(r"\s+", " ", s).strip()


# 采集脚本四个 marked 正则，顺序固定
PATS = [
    ("hash", r"####\s*(-?[\d,]+(?:\.\d+)?))"),
    ("boxed", r"\\boxed\s*\{([^}]*)\}"),
    ("answer_is", r"(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?))"),
    ("answer_loose", r"answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?))"),
]

# raw 文本标记计数（独立于清洗顺序）
RAW_MARKS = [
    ("hash", r"####"),
    ("boxed", r"\\boxed"),
    ("answer", r"answer"),
]


def num_parse(v):
    v = v.replace("$", "").replace(",", "").replace("%", "").strip()
    if "/" in v:
        return None
    try:
        return float(v)
    except Exception:
        return None


rows_out = []
for qid in sorted(chains.keys()):
    ch = chains[qid]
    p = p762[qid]
    text = ch["text"]
    t = norm_final(text)
    rec = {
        "qid": qid,
        "method": p["model_final_method"],
        "mf": p["model_final"],
        "gf": p["gold_final"],
        "v4_label": p["v4_label"],
        "n_vp": p["n_vp"],
        "clean_len": len(t),
    }

    # raw 标记次数
    raw = {}
    for name, pat in RAW_MARKS:
        raw[name] = len(re.findall(pat, text, re.I))
    rec["raw_marks"] = raw

    if p["model_final_method"] != "marked":
        rows_out.append(rec)
        continue

    # 采集路径：按顺序跑四个正则，第一个非空取末候选
    hit = None
    for name, pat in PATS:
        ms = re.findall(pat, t, re.I)
        if ms:
            # 取最后一个 match 的位置（归一化）
            matches = list(re.finditer(pat, t, re.I))
            last = matches[-1]
            cand = ms[-1].strip()
            rec["hit_pat"] = name
            rec["cand_str"] = cand
            rec["cand_pos_norm"] = round(last.start() / max(1, len(t)), 3)
            rec["cand_parse"] = num_parse(cand)
            rec["cand_at_tail"] = last.start() >= len(t) * 0.7
            hit = True
            break
    if hit is None:
        rec["hit_pat"] = None
        rec["cand_str"] = None
    rec["ambiguity"] = (raw["boxed"] >= 2) or (raw["answer"] >= 2) or (raw["hash"] >= 2)
    rows_out.append(rec)

# 汇总
marked = [r for r in rows_out if r["method"] == "marked"]
summary = {
    "n_total": len(rows_out),
    "n_marked": len(marked),
    "hit_pat_counter": {},
    "cand_at_tail_counter": {"tail": 0, "middle": 0},
    "ambiguity_true": [],
    "cand_parse_eq_mf": 0,
    "cand_parse_ne_mf": [],
}
for r in marked:
    summary["hit_pat_counter"][r.get("hit_pat")] = summary["hit_pat_counter"].get(r.get("hit_pat"), 0) + 1
    if r.get("cand_at_tail"):
        summary["cand_at_tail_counter"]["tail"] += 1
    else:
        summary["cand_at_tail_counter"]["middle"] += 1
    if r.get("ambiguity"):
        summary["ambiguity_true"].append(r["qid"])
    if r.get("cand_parse") is not None and r.get("mf") is not None and abs(r["cand_parse"] - r["mf"]) < 1e-6:
        summary["cand_parse_eq_mf"] += 1
    else:
        summary["cand_parse_ne_mf"].append(r["qid"])

result = {"summary": summary, "rows": rows_out}
with open(OUT, "w") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)
print(json.dumps(summary, ensure_ascii=False, indent=2))
for r in marked:
    print(r["qid"], r.get("hit_pat"), r.get("cand_str"), "pos=", r.get("cand_pos_norm"),
          "tail=", r.get("cand_at_tail"), "amb=", r["ambiguity"], "mf=", r["mf"], "gf=", r["gf"], r["v4_label"])
