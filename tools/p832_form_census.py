# 832 全量 20 道 v4 链文本形态普查
# 接 831：四道锚洞已判正常链，本轮把口径扩到全部 20 道，做形态计数普查。
# 脚本只给行内数字、运算符、等式、LaTeX、字母词数与可疑非词串粗扫；
# 乱码型 / 替换型定性由人工读文复核，脚本不自动下崩页结论。
# 纯本地静态，不调云端 API，不加载模型。

import json, re, sys, os, importlib.util

BASE = os.path.dirname(os.path.abspath(__file__))
REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, REPORTS)

def load_jsonl(path):
    out = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

chains = {d["qid"]: d for d in load_jsonl(os.path.join(REPORTS, "p514_chains.jsonl"))}
vp4 = {d["qid"]: d for d in load_jsonl(os.path.join(REPORTS, "p762_value_points.jsonl"))}

spec = importlib.util.spec_from_file_location("q509_pool", os.path.join(REPORTS, "q509_pool.py"))
QP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(QP)

DIGIT = re.compile(r"[0-9]")
OP = re.compile(r"[+\-*/×÷]")
EQ = re.compile(r"=")
LATEX = re.compile(r"\\frac|\\times|\\boxed|\\[|\\]")
WORD = re.compile(r"[A-Za-z]{2,}")
# 粗判非词：长度 3+ 的字母串但不含元音（英文成词基本含 a e i o u y）
NONWORD = re.compile(r"[A-Za-z]{3,}")
VOWELS = set("aeiouyAEIOUY")

def shape_row(text):
    t = text.strip()
    words = WORD.findall(t)
    nonwords = [w for w in NONWORD.findall(t) if not any(c in VOWELS for c in w)]
    # 非 ASCII 杂字符（除空白与常见标点数学符号）
    odd = [ch for ch in t if ord(ch) > 127 and ch not in "，。、；：？！（）《》“”"]
    return {
        "has_digit": bool(DIGIT.search(t)),
        "has_op": bool(OP.search(t)),
        "has_eq": bool(EQ.search(t)),
        "has_latex": bool(LATEX.search(t)),
        "n_words": len(words),
        "n_nonword": len(nonwords),
        "nonword_tokens": nonwords,
        "odd_chars": sorted(set(odd)),
        "raw": t,
    }

report = {"chains": [], "summary": {}}
buckets = {"OK": [], "BAD": [], "UNJ": []}

for q in sorted(chains):
    c = chains[q]
    v4 = vp4[q]
    item = QP.pure[q]
    gold = item["answer"].split("####")[-1].strip()
    lines = c["text"].split("\n")
    rows = []
    multi_vp_rows = 0
    suspect_rows = []
    for i, ln in enumerate(lines, 1):
        row = shape_row(ln)
        row["line"] = i
        row["vp"] = [x for x in v4["vp"] if x.get("line") == i]
        row["n_vp"] = len(row["vp"])
        if row["n_vp"] >= 2:
            multi_vp_rows += 1
        # 可疑行：含不含元音的非词串，或含 odd 杂字符，或词数为 0 但有字母
        if row["n_nonword"] >= 1 or row["odd_chars"]:
            suspect_rows.append({"line": i, "nonword": row["nonword_tokens"],
                                 "odd": row["odd_chars"], "raw": row["raw"]})
        rows.append(row)
    label = v4["label"]
    v4label = v4["v4_label"]
    entry = {
        "qid": q,
        "gold_final": gold,
        "model_final": v4["model_final"],
        "label": label,
        "v4_label": v4label,
        "n_lines": len(lines),
        "n_steps": c["n_steps"],
        "n_vp": len(v4["vp"]),
        "n_multi_vp_rows": multi_vp_rows,
        "n_eq_rows": sum(1 for r in rows if r["has_eq"]),
        "n_digit_rows": sum(1 for r in rows if r["has_digit"]),
        "n_suspect_rows": len(suspect_rows),
        "suspect_rows": suspect_rows,
        "rows": rows,
    }
    report["chains"].append(entry)
    buckets[label].append(q)

# 分组汇总：可疑行、多候选行、等式行
def agg(qs):
    if not qs:
        return {"n": 0}
    es = [e for e in report["chains"] if e["qid"] in qs]
    return {
        "n": len(es),
        "lines": sum(e["n_lines"] for e in es),
        "vp": sum(e["n_vp"] for e in es),
        "multi_vp_rows": sum(e["n_multi_vp_rows"] for e in es),
        "eq_rows": sum(e["n_eq_rows"] for e in es),
        "suspect_rows": sum(e["n_suspect_rows"] for e in es),
        "suspect_q": [e["qid"] for e in es if e["n_suspect_rows"] > 0],
    }

report["summary"] = {
    "total": len(chains),
    "by_label": {k: agg(v) for k, v in buckets.items()},
    "note": "可疑行仅为不含元音非词串/杂字符粗扫命中；乱码型/替换型定性由人工读文复核，脚本不下崩页结论。",
}

out = os.path.join(BASE, "p832_form_census.json")
with open(out, "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("题数:", report["summary"]["total"])
for e in report["chains"]:
    print(f"q{e['qid']:2d} {e['label']:4s}/{e['v4_label']:4s} gold={e['gold_final']:>7} "
          f"model={e['model_final']} lines={e['n_lines']:2d} steps={e['n_steps']} "
          f"vp={e['n_vp']:2d} multiVP={e['n_multi_vp_rows']} eq={e['n_eq_rows']:2d} "
          f"suspect={e['n_suspect_rows']}")
print("汇总:", json.dumps(report["summary"]["by_label"], ensure_ascii=False))
print("读数落盘:", out)
