import json, os, hashlib

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = "/home/user/Doubao/chats/38439031943973378/p930"

# 本轮（930）人工裁决：11 道 OK 规则干净 + q11 不可判；929 已裁 8 题从旧表读回
new_verdict = {
    1: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "5*0.6=3、16/2=8、8*5=40、8*3=24、40+24=64 自洽；末值 64 对"},
    3: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "40×10=400、10×1.2=12、5×12=60、400+60=460 自洽；末值 460 对"},
    7: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "20×0.20=4、20−4=16、16×0.25=4、16−4=12、12/20×100=60% 自洽；末值 60 对"},
    8: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "叙述句为主，末值对；规则围栏未响",
        "note": "80+150 未写成等式行；末值 230 对；mf 走 last-line 兜底"},
    9: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "700+450=1150、1150×50=57500 自洽；末值 57500 对"},
    10: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "4+2=6、1+1=2、12−6=6、12/4=3、3−2=1、6/1=6 自洽；末值 6 对"},
    13: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "40+20=60、80+20=100；括号内 (80+60+100) 三元未被截断，240/3=80 自洽；末值 80 对"},
    14: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "13×15=195、8×20=160、160+5=165、195−165=30、30/15=2 自洽；末值 2 对"},
    16: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "20/10=2、2×10=20、20×2=40、40−20=20 自洽；末值 20 对；n_steps=46 系历史重复 answer 复读段"},
    18: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "200/40=5、5×2=10、40×5=200、40×1.5=60、60×10=600、600+200=800 自洽；末值 800 对"},
    19: {"verdict": "rule_clean", "error_type": "无", "type_fine": "无",
        "root_cause_layer": "链内算术自洽，末值对；规则围栏未响",
        "note": "6×140=840、140−14=126、6×126=756、840+756=1596 自洽；嵌套括号表达式未被截断；末值 1596 对"},
    11: {"verdict": "unjudgeable", "error_type": "不可判", "type_fine": "不可判",
         "root_cause_layer": "代码风格链：sympy/Rational 分步，无自然语言等式行可复算；分数结果与金标口径不一致",
         "note": "mf=None，method=fraction:155/18，金标 15；v3=UNJ、v4=BAD；按 PIT-1842 单列桶，不进错误组，不计入 recall/precision"},
}

p514 = {}
for line in open(os.path.join(REPORTS, "p514_chains.jsonl"), encoding="utf-8"):
    o = json.loads(line)
    p514[o["qid"]] = o
p762 = {}
for line in open(os.path.join(REPORTS, "p762_value_points.jsonl"), encoding="utf-8"):
    o = json.loads(line)
    p762[o["qid"]] = o

# 读回 929 已裁 8 题
prev = json.load(open(os.path.join(REPORTS, "p929_audit_step_annotation.json"), encoding="utf-8"))
prev_map = {c["qid"]: c for c in prev["cases"]}

cases = []
for q in sorted(p514):
    p = p514[q]
    c = p762[q]
    if q in prev_map:
        pc = prev_map[q]
        entry = {
            "qid": q,
            "v4_label": c.get("v4_label"),
            "model_final": c.get("model_final"),
            "gold_final": c.get("gold_final"),
            "final_method": c.get("model_final_method"),
            "rule_n_bad": p["n_bad"],
            "rule_first_err": p["first_err"],
            "flagged_line": pc.get("flagged_line"),
            "expected_recompute": pc.get("expected_recompute"),
            "verdict": pc["verdict"],
            "error_type": pc["error_type"],
            "type_fine": pc.get("type_fine", "事实/口径" if q in (0, 6) else "逻辑" if q in (2, 15) else "无"),
            "root_cause_layer": pc["root_cause_layer"],
            "note": pc["note"],
            "audit_round": 929,
        }
    else:
        v = new_verdict[q]
        entry = {
            "qid": q,
            "v4_label": c.get("v4_label"),
            "model_final": c.get("model_final"),
            "gold_final": c.get("gold_final"),
            "final_method": c.get("model_final_method"),
            "rule_n_bad": p["n_bad"],
            "rule_first_err": p["first_err"],
            "flagged_line": None,
            "expected_recompute": None,
            "verdict": v["verdict"],
            "error_type": v["error_type"],
            "type_fine": v["type_fine"],
            "root_cause_layer": v["root_cause_layer"],
            "note": v["note"],
            "audit_round": 930,
        }
    cases.append(entry)

# 混淆表（v4 口径，q11 单列）
bad = [c for c in cases if c["v4_label"] == "BAD" and c["verdict"] != "unjudgeable"]
ok = [c for c in cases if c["v4_label"] == "OK"]
unj = [c for c in cases if c["verdict"] == "unjudgeable"]
tp = [c for c in bad if c["rule_n_bad"] >= 1]
fn = [c for c in bad if c["rule_n_bad"] == 0]
fp = [c for c in ok if c["rule_n_bad"] >= 1]
tn = [c for c in ok if c["rule_n_bad"] == 0]

out = {
    "round": 930,
    "scope": "标注 gate 20 题全表复核：929 裁 8 题 + 930 补 11 道 OK 干净 + q11 不可判",
    "cases": cases,
    "summary": {
        "confusion": {
            "TP": len(tp), "FN": len(fn), "FP": len(fp), "TN": len(tn),
            "UNJ": len(unj),
            "FN_qids": [c["qid"] for c in fn],
            "FP_qids": [c["qid"] for c in fp],
            "TN_qids": [c["qid"] for c in tn],
            "UNJ_qids": [c["qid"] for c in unj],
        },
        "rule_failure_layers": [
            "召回失效（红组漏标）：4 道自然 BAD 规则 n_bad=0 全漏；错在题意/逻辑/单位步序层，围栏内无可复算等式（PIT-1867）",
            "精确率失效（绿组误报）：4 道 OK 被三元加法截断误报（PIT-1861，含括号包裹形态，q13 括号三元未触发）",
            "不可判单列：q11 代码风格链+分数结果，不进错误组、不计 recall/precision（PIT-1842）",
        ],
        "error_type_fine": {
            "事实/口径理解": [0, 6],
            "逻辑推理": [2, 15],
            "无（规则误报）": [4, 5, 12, 17],
            "无（链内自洽）": [1, 3, 7, 8, 9, 10, 13, 14, 16, 18, 19],
            "不可判": [11],
        },
        "key_conclusion": [
            "规则标注在 20 题上 TP0/FN4/FP4/TN11：召回在题意/逻辑类上结构性为 0，不靠修正则恢复；首错步金标必须人工裁",
            "绿侧（干净样本不误报）本轮补齐 11 道 OK 复核；红侧（已知坏样本召回）只有自然错题，未人工构造围栏外错误类型样本验召回——缺口挂明处",
            "裁判细档（计算/逻辑/事实/跳步）本轮只落到事实/口径、逻辑两层，跳步/事实档待审计集扩样",
        ],
        "caveat": "20 题小样本不外推；规则读数基于 p514/p762 落盘摘要，未重跑上游采集；错误类型分层为人工粗判",
    },
}

os.makedirs(REPORTS, exist_ok=True)
dst = os.path.join(REPORTS, "p930_audit_step_annotation.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
json.dump(out, open(os.path.join(BASE, "p930_audit_step_annotation.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("cases", len(cases), "TP", len(tp), "FN", len(fn), "FP", len(fp), "TN", len(tn), "UNJ", len(unj))
print("md5", hashlib.md5(open(dst, "rb").read()).hexdigest())
for c in cases:
    print("q%d %s %s n_bad=%s" % (c["qid"], c["v4_label"], c["verdict"], c["rule_n_bad"]))
