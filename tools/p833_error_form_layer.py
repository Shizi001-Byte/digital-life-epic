# 833 错误形态分层静态台账
# 接景华 1941 独立不等于不同错：独立源在必然错（算术偏差、题意误读）上仍会同错，
# 只能分开偶然错（笔误、串行）。本脚本对 bad / unj 五道逐道整理链文与末值落点通道，
# 错层与必然偶然档位为人工复核标注字段，脚本不自动下错因结论。
# 纯本地静态，不调云端 API，不加载模型。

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

# 人工复核标注（仅记录链文可见算步与外部锚反推的观测形态，错因机制挂起）
# 档位：inevitable 必然错候选 / accidental 偶然错候选 / unjudgeable 不可判
MANUAL = {
    0: {
        "obs_layer": "题意与百分比语义理解；末值落在叙述句，纯算术尺子漏采",
        "tier": "inevitable",
        "note": "链内可见增值 150% 按乘 1.5 处理；末值 65000 未被 CHAIN 等式通道采到，采集缺口叠加",
    },
    2: {
        "obs_layer": "流程与题意理解；中断前耗时与重启全程的归属",
        "tier": "inevitable",
        "note": "模型把已下 40% 与重启重下时间重复或遗漏；末值 100 落末句",
    },
    6: {
        "obs_layer": "计算口径或题意边界；年收入与年成本口径",
        "tier": "inevitable",
        "note": "净 7.5 每年，90 除 7.5 得 12；与金标 13 差 1，算术口径或题意边界待分步量锚",
    },
    15: {
        "obs_layer": "题意理解与算式构造；第一天时长被重复乘天数",
        "tier": "inevitable",
        "note": "3 小时乘 3 天得 9 小时，另两天 1.5 乘 2 得 3；一周 12 小时，60 除 12 得 5；金标 10 对应总时长 6 小时",
    },
    11: {
        "obs_layer": "不可判；分数形态双端尺子不一致，代码块 sympy 分数答案",
        "tier": "unjudgeable",
        "note": "模型 155 比 18，金标 15；分数提取缺口与题意计算混叠，不可判错因",
    },
}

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
    channels = []
    key_values = []
    for i, ln in enumerate(lines, 1):
        if CODEBLOCK.search(ln):
            in_code = not in_code
            channels.append({"line": i, "channel": "codeblock"})
            continue
        if BOXED.search(ln):
            channels.append({"line": i, "channel": "boxed"})
        elif EQ.search(ln) and DIGIT.search(ln):
            channels.append({"line": i, "channel": "arith_eq"})
        elif DIGIT.search(ln) and not in_code:
            channels.append({"line": i, "channel": "narrative"})
        for num in DIGIT.findall(ln):
            if num not in key_values:
                key_values.append(num)
    m = MANUAL[q]
    entry = {
        "qid": q,
        "label": v4["label"],
        "v4_label": v4["v4_label"],
        "gold_final": v4["gold_final"],
        "model_final": v4["model_final"],
        "question": item["question"],
        "n_lines": len(lines),
        "n_steps": c["n_steps"],
        "n_vp": len(v4["vp"]),
        "channels": channels,
        "key_values": key_values,
        "obs_layer": m["obs_layer"],
        "tier": m["tier"],
        "note": m["note"],
    }
    report["chains"].append(entry)
    tiers[m["tier"]].append(q)

report["summary"] = {
    "n_bad_unj": len(report["chains"]),
    "tiers": {k: v for k, v in tiers.items()},
    "rule": "观测错层来自链文可见算步加外部金标锚；错因机制（注意力/先验/检索）挂起待分步量锚与第二权重对照；同型重复独立性现有 vp 无错误类型口径，不提前合并也不提前当独立样本。",
    "jinghua_1941": "引第三源仲裁别假设独立即正确：必然错独立源会同错，只有偶然错能靠独立源分开；形态量能筛不能判。",
}

out = os.path.join(BASE, "p833_error_form_layer.json")
with open(out, "w") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)

print("bad/unj 题数:", report["summary"]["n_bad_unj"])
for e in report["chains"]:
    print(f"q{e['qid']:2d} {e['label']:4s}/{e['v4_label']:4s} gold={e['gold_final']:>7} "
          f"model={str(e['model_final']):>7} tier={e['tier']:13s} vp={e['n_vp']} "
          f"ch={[x['channel'] for x in e['channels']]}")
print("分层:", json.dumps(report["summary"]["tiers"], ensure_ascii=False))
print("读数落盘:", out)
