import json, os, hashlib

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = "/home/user/Doubao/chats/38439031943973378/p929"

# 人工裁决（主 Agent 逐题读链后判断）；规则读数从上游载体回抓
verdict = {
    0: {"verdict": "rule_miss", "error_type": "题意误读（增值口径）",
        "root_cause_layer": "题意/逻辑层：规则围栏只复算算术等式，覆盖不到题意理解与推理逻辑错",
        "flagged_line": None, "expected_recompute": None,
        "note": "链内 130000×1.5=195000、195000−130000=65000 自洽；错在增值口径与初值理解；mf=0.0 系 last-line 兜底造值"},
    2: {"verdict": "rule_miss", "error_type": "逻辑错（重启时长推理）",
        "root_cause_layer": "题意/逻辑层：规则围栏覆盖不到推理步骤错",
        "flagged_line": None, "expected_recompute": None,
        "note": "链内 120/2=60、60+20=80、80+20=100 自洽；中断后重启的时长推理错"},
    6: {"verdict": "rule_miss", "error_type": "题意口径差",
        "root_cause_layer": "题意层：规则围栏覆盖不到题意数字口径",
        "flagged_line": None, "expected_recompute": None,
        "note": "7×1.5=10.5、10.5−3=7.5、90/7.5=12 自洽；与金标 13 的口径差在题意层"},
    15: {"verdict": "rule_miss", "error_type": "步序/单位混淆",
         "root_cause_layer": "推理逻辑层：规则围栏覆盖不到单位与步序错",
         "flagged_line": None, "expected_recompute": None,
         "note": "9+3=12、60/12=5 自洽；days/hours 混淆导致末值 5 对金标 10"},
    4: {"verdict": "rule_false_alarm", "error_type": "无（规则误报）",
        "root_cause_layer": "规则缺陷：三元加法被二元 EQ 正则截断首项（PIT-1861）",
        "flagged_line": "180+126 = 366", "expected_recompute": 306.0,
        "note": "模型总和行 60+180+126=366 正确；规则截成后两项 180+126=306≠366 误判 bad；末值 366 对"},
    5: {"verdict": "rule_false_alarm", "error_type": "无（规则误报）",
        "root_cause_layer": "规则缺陷：三元加法被二元 EQ 正则截断首项（PIT-1861）",
        "flagged_line": "160+330 = 694", "expected_recompute": 490.0,
        "note": "模型总和行 204+160+330=694 正确；截成 160+330=490≠694 误判；末值 694 对"},
    12: {"verdict": "rule_false_alarm", "error_type": "无（规则误报）",
         "root_cause_layer": "规则缺陷：三元加法被二元 EQ 正则截断首项（PIT-1861）",
         "flagged_line": "15+6 = 33", "expected_recompute": 21.0,
         "note": "模型总和行 12+15+6=33 正确；截成 15+6=21≠33 误判；末值 2 对"},
    17: {"verdict": "rule_false_alarm", "error_type": "无（规则误报）",
         "root_cause_layer": "规则缺陷：三元加法被二元 EQ 正则截断首项（PIT-1861）",
         "flagged_line": "28 + 56 = 104", "expected_recompute": 84.0,
         "note": "模型总和行 20+28+56=104 正确；截成 28+56=84≠104 误判；末值 104 对"},
}

# 回抓上游规则读数与末值
p514 = {}
for line in open(os.path.join(REPORTS, "p514_chains.jsonl")):
    o = json.loads(line)
    p514[o["qid"]] = o
p762 = {}
for line in open(os.path.join(REPORTS, "p762_value_points.jsonl")):
    o = json.loads(line)
    p762[o["qid"]] = o

cases = []
for q in sorted(verdict):
    v = verdict[q]
    p = p514[q]
    c = p762[q]
    cases.append({
        "qid": q,
        "v4_label": c.get("v4_label"),
        "model_final": c.get("model_final"),
        "gold_final": c.get("gold_final"),
        "final_method": c.get("model_final_method"),
        "rule_n_bad": p["n_bad"],
        "rule_first_err": p["first_err"],
        "flagged_line": v["flagged_line"],
        "expected_recompute": v["expected_recompute"],
        "verdict": v["verdict"],
        "error_type": v["error_type"],
        "root_cause_layer": v["root_cause_layer"],
        "note": v["note"],
    })

red = [c for c in cases if c["v4_label"] == "BAD"]
green = [c for c in cases if c["v4_label"] == "OK"]
out = {
    "round": 929,
    "scope": "标注 gate 8 题人工裁决：红组 BAD q0/2/6/15，绿组 OK q4/5/12/17",
    "cases": cases,
    "summary": {
        "red_group": "4/4 rule_miss：规则在算术层无 bad 可标；错因全在题意/逻辑层，围栏内无可复算等式",
        "green_group": "4/4 rule_false_alarm：全为三元加法被二元 EQ 截断（PIT-1861）",
        "key_conclusion": [
            "规则标注两道失效根因分层：①口径覆盖缺陷——只复算算术等式，抓不到题意/逻辑错（红组全漏）；②正则截断缺陷——三元和被二元 EQ 截断误报（绿组全错）",
            "即便修掉三元截断，红组仍全漏：题意/逻辑错在围栏内没有可复算等式；首错步金标必须人工裁，规则只能作辅助筛",
            "判决设计里「正则匹配分步结果标首个错误步」的口径，对题意/逻辑错题先天不成立",
        ],
        "caveat": "8 题小样本，不外推；规则读数基于 p514/p762 落盘，未重跑上游采集",
    },
}

os.makedirs(REPORTS, exist_ok=True)
dst = os.path.join(REPORTS, "p929_audit_step_annotation.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
# 本地副本
json.dump(out, open(os.path.join(BASE, "p929_audit_step_annotation.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("cases", len(cases), "red", len(red), "green", len(green))
print("md5", hashlib.md5(open(dst, "rb").read()).hexdigest())
for c in cases:
    print("q%d %s %s n_bad=%s first_err=%s" % (c["qid"], c["v4_label"], c["verdict"], c["rule_n_bad"], c["rule_first_err"]))
