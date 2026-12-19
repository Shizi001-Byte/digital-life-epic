# 834 分层台账依据留痕静态脚本
# 接景华 1942：手数错一次被脚本抓住，每个数须留可复核打印。833 人工分层台账只落了档位结论，
# 本轮把逐题链文原文行、vp 成员、锚值、依据行号一并落盘，事后可回查；档位仍为人工复核标注，
# 脚本只摘原文与通道，不自动下错因结论。纯本地静态，不调云端 API，不加载模型。

import json, re, os, sys, importlib.util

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

DIGIT = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")
EQ = re.compile(r"=")
BOXED = re.compile(r"\\boxed")
CODEBLOCK = re.compile(r"```")

# 人工复核标注（沿用 833 台账，档位与错层为人工判断；evidence_lines 为支撑该判断的链文行号，
# 脚本只按行号摘原文，不生成结论。错因机制挂起待分步量锚与第二权重对照。）
MANUAL = {
    0: {
        "tier": "inevitable",
        "obs_layer": "题意与百分比语义理解；末值落在叙述句，纯算术尺子漏采",
        "note": "链内可见增值 150% 按乘 1.5 处理；末值 65000 未被 CHAIN 等式通道采到，采集缺口叠加",
        "evidence_lines": [1, 2, 3],
    },
    2: {
        "tier": "inevitable",
        "obs_layer": "流程与题意理解；中断前耗时与重启全程的归属",
        "note": "模型把已下 40% 与重启重下时间重复或遗漏；末值 100 落末句",
        "evidence_lines": [3, 6, 8, 9, 11, 14, 17, 24],
    },
    6: {
        "tier": "inevitable",
        "obs_layer": "计算口径或题意边界；年收入与年成本口径",
        "note": "净 7.5 每年，90 除 7.5 得 12；与金标 13 差 1，算术口径或题意边界待分步量锚",
        "evidence_lines": [3, 7, 11, 15],
    },
    11: {
        "tier": "unjudgeable",
        "obs_layer": "不可判；分数形态双端尺子不一致，代码块 sympy 分数答案",
        "note": "模型 155 比 18，金标 15；分数提取缺口与题意计算混叠，不可判错因",
        "evidence_lines": [1, 5, 6, 7, 10, 13, 29, 30],
    },
    15: {
        "tier": "inevitable",
        "obs_layer": "题意理解与算式构造；第一天时长被重复乘天数",
        "note": "3 小时乘 3 天得 9 小时，另两天 1.5 乘 2 得 3；一周 12 小时，60 除 12 得 5；金标 10 对应总时长 6 小时",
        "evidence_lines": [1, 2, 3, 4, 5],
    },
}

def channel_of(ln, in_code):
    if BOXED.search(ln):
        return "boxed"
    if EQ.search(ln) and DIGIT.search(ln):
        return "arith_eq"
    if DIGIT.search(ln) and not in_code:
        return "narrative"
    return "other"

report = {"chains": [], "summary": {}}
tiers = {"inevitable": [], "accidental": [], "unjudgeable": []}

for q in sorted(chains):
    v4 = vp4[q]
    if v4["v4_label"] != "BAD" and v4["label"] != "UNJ":
        continue
    c = chains[q]
    item = QP.pure[q]
    lines = c["text"].split("\n")
    in_code = False
    line_records = []
    for i, ln in enumerate(lines, 1):
        if CODEBLOCK.search(ln):
            in_code = not in_code
            line_records.append({"line": i, "channel": "codeblock", "text": ln})
            continue
        ch = channel_of(ln, in_code)
        line_records.append({"line": i, "channel": ch, "text": ln})

    m = MANUAL[q]
    evidence = [rec for rec in line_records if rec["line"] in m["evidence_lines"]]
    entry = {
        "qid": q,
        "label": v4["label"],
        "v4_label": v4["v4_label"],
        "gold_final": v4["gold_final"],
        "model_final": v4["model_final"],
        "model_final_method": v4.get("model_final_method"),
        "question": item["question"],
        "n_lines": len(lines),
        "n_steps": c["n_steps"],
        "n_vp": len(v4["vp"]),
        "vp": v4["vp"],
        "lines": line_records,
        "manual": {
            "tier": m["tier"],
            "obs_layer": m["obs_layer"],
            "note": m["note"],
            "evidence_lines": m["evidence_lines"],
            "evidence_text": evidence,
        },
    }
    report["chains"].append(entry)
    tiers[m["tier"]].append(q)

report["summary"] = {
    "anchors": {"pure_pool": len(QP.pure), "chains": len(chains), "v4_rows": len(vp4),
                "bad_unj": len(report["chains"])},
    "tiers": tiers,
    "evidence_rule": "evidence_text 由脚本按 evidence_lines 从原文摘出，未改写；档位/错层为人工复核标注，脚本不自动下错因结论。",
    "jinghua_1942": "第三本精度 85.2%（非同向比 0.981）；形近专名错独立源重犯 15% 量级；独立源异议也须再分真错与异体；手填数须留可复核打印与依据行。",
}

out = os.path.join(BASE, "p834_evidence_trace.json")
with open(out, "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("对账锚: pure", len(QP.pure), "chains", len(chains), "v4", len(vp4), "bad/unj", len(report["chains"]))
for e in report["chains"]:
    m = e["manual"]
    print(f"q{e['qid']:2d} {e['label']:4s}/{e['v4_label']:4s} gold={e['gold_final']:>7} "
          f"model={str(e['model_final']):>7} tier={m['tier']:13s} vp={e['n_vp']} "
          f"ev={m['evidence_lines']}")
print("分层:", json.dumps(tiers, ensure_ascii=False))
print("读数落盘:", out)
