# 831 锚洞链文本分型静态核查
# 接景华 1939 第三节：判崩先分型（乱码型 / 替换型），不拿错处数目当可靠性代理。
# 本脚本只做形态计数与候选落位，乱码型 / 替换型的定性由人工读文复核，脚本不自动下崩页结论。
# 纯本地静态，不调云端 API，不加载模型。

import json, re, sys, importlib.util, os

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
vp3 = {d["qid"]: d for d in load_jsonl(os.path.join(REPORTS, "p761_value_points.jsonl"))}

spec = importlib.util.spec_from_file_location("q509_pool", os.path.join(REPORTS, "q509_pool.py"))
QP = importlib.util.module_from_spec(spec)
spec.loader.exec_module(QP)

DIGIT = re.compile(r"[0-9]")
OP = re.compile(r"[=+\-*/×÷]")
LATEX = re.compile(r"\\\[|\\\]|\\frac|\\times|\\times|\(|\)|\\boxed")

# 锚洞：v4 链候选集里没有金标末值（与前序台账一致：q0/q2/q6/q15）
ANCHOR_HOLES = [0, 2, 6, 15]

def row_shape(text):
    # 形态计数：行内是否出现数字、运算符、等号、LaTeX 包裹
    has_digit = bool(DIGIT.search(text))
    has_op = bool(OP.search(text))
    has_latex = bool(LATEX.search(text))
    # 字母词个数（粗判成词）
    words = re.findall(r"[A-Za-z]{2,}", text)
    return {"has_digit": has_digit, "has_op": has_op, "has_latex": has_latex,
            "n_words": len(words), "raw": text.strip()}

report = {"anchor_holes": [], "summary": {}}

for q in ANCHOR_HOLES:
    c = chains[q]
    v4 = vp4[q]
    item = QP.pure[q]
    gold = item["answer"].split("####")[-1].strip()
    lines = c["text"].split("\n")
    rows = []
    for i, ln in enumerate(lines, 1):
        row = row_shape(ln)
        row["line"] = i
        row["vp"] = [x for x in v4["vp"] if x.get("line") == i]
        rows.append(row)
    # 链内候选值集合（容差在对账脚本里处理，这里只列数值）
    cand_vals = [x.get("value") for x in v4["vp"]]
    hole = {
        "qid": q,
        "gold_final": gold,
        "model_final": v4["model_final"],
        "label": v4["label"],
        "v4_label": v4["v4_label"],
        "n_lines": len(lines),
        "n_steps": c["n_steps"],
        "candidate_values": cand_vals,
        "rows": rows,
    }
    report["anchor_holes"].append(hole)

# 汇总：四道锚洞每行形态计数（人工判型依据，不下崩页结论）
normal_rows = 0
for h in report["anchor_holes"]:
    for r in h["rows"]:
        if r["has_digit"] or r["n_words"] >= 2:
            normal_rows += 1
report["summary"] = {
    "n_holes": len(ANCHOR_HOLES),
    "rows_with_digit_or_words": normal_rows,
    "note": "乱码型 / 替换型定性由人工读文复核；脚本只提供行内数字、运算符、词数形态计数。",
}

out = os.path.join(BASE, "p831_chain_form_split.json")
with open(out, "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("锚洞题数:", report["summary"]["n_holes"])
for h in report["anchor_holes"]:
    print(f"q{h['qid']} gold={h['gold_final']} model={h['model_final']} "
          f"lines={h['n_lines']} steps={h['n_steps']} vp={h['candidate_values']}")
print("读数落盘:", out)
