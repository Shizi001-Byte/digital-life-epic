# -*- coding: utf-8 -*-
# p839_final_trace.py
# model_final 抽取溯源对账（纯本地静态，不调 API、不加载模型）。
# 背景：838 已坐实末值围栏（CHAIN 等式行）与末值抽取（marked 路径）是两套口径；
# 本轮把排查对象从「vp 是否收录」转到「model_final 这个值本身是从链文哪条路径、哪一行抽来的」。
# 复刻 p761_collect_v3.py 的 latex_clean / norm_final / model_steps / model_final 抽取顺序，
# 但每个正则分支回传命中片段与数值，不直接采信落盘 method；再把落盘 model_final 数值
# 回链文逐行定位（末行 / 中间行 / 未命中）。
# 口径声明：
#   1. 链文来自 p514_chains.jsonl 的 text；steps 由 CHAIN 等式正则现场重抽（p514 未存 steps）。
#   2. 数值比对容差 1e-6；None 不比对。
#   3. 本脚本只记录抽取路径与命中位置，不下「模型答对/答错」结论；错因归金标侧末值尺。
# 嫌疑标签（观察分类，不等于错因）：
#   disk_absent_in_old_chain  落盘值在 v4 旧链任何一行都找不到（v3 正文未回存，成因不可观测）
#   marked_value_mismatch     marked 分支命中片段数值与落盘值不一致
#   method_mismatch            落盘 method 与独立重跑路径不一致
#   rule_defect_zero           复刻值 0.0 为规则缺陷产物（折叠换行 + 千分位分词取末尾段）
#   method_label_jitter        路径标签不一致但两值一致，属 method 标注随清洗顺序抖动
#   v3_unobservable            旧链另有末值，disk 值差异来自 v3 新链，正文未回存不可观测

import json
import os
import re
import sys

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, REPORTS)

D = r"\$?\d[\d,]*(?:\.\d+)?"
NUMSTR = r"[\d,./-]+"
CHAIN = re.compile(r"(" + D + r"(?:\s*[+\-*/xX×÷]\s*" + D + r")+)\s*=\s*\$(" + D + r")")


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
    s = s.replace("\\[", " ").replace("\\]", " ").replace("\\(", " ").replace("\\)", " ")
    s = re.sub(r"\\[a-zA-Z]+", " ", s)
    return s


def norm_final(s):
    s = latex_clean(s).replace("$", " ").replace("{", " ").replace("}", " ").replace(",", " ")
    return re.sub(r"\s+", " ", s).strip()


def clean_num(s):
    return float(s.replace("$", "").replace(",", "").replace("%", "").strip())


def model_steps(text):
    vals = []
    for n, line in enumerate(text.split("\n")):
        for m in CHAIN.finditer(latex_clean(line)):
            try:
                vals.append(dict(v=clean_num(m.group(2)), line=n + 1))
            except Exception:
                pass
    return vals


# 复刻 model_final 四个 marked 分支 + last-line + last-rhs，分支名与捕获片段一并回传
# 正则只抓宽松数字串（NUMSTR），负号/小数/分数的解析在代码侧完成，避免可选分组嵌套。
BRANCH_PATS = [
    ("hash", r"####\s*(" + NUMSTR + r")"),
    ("boxed", r"\\boxed\s*\{([^}]*)\}"),
    ("answer_is", r"(?:correct\s+)?answer\s+is:?\s*\$?\s*(" + NUMSTR + r")"),
    ("answer_alt", r"answer\s+is:?\s*\$?\s*(" + NUMSTR + r")"),
]


def trace_final(text, steps):
    """返回 dict：branch/value/capture/branch_hits/last_line_note。"""
    t = norm_final(text)
    for bname, pat in BRANCH_PATS:
        ms = re.findall(pat, t, re.I)
        if ms:
            v = ms[-1].strip()
            if "/" in v:
                return dict(branch="fraction:" + v, value=None, capture=v, branch_hits=ms)
            return dict(branch="marked", mark_branch=bname,
                        value=float(v.replace(",", "")), capture=v, branch_hits=ms)
    lines = [l for l in t.split("\n") if l.strip()]
    if lines:
        last = lines[-1]
        nums = re.findall(r"\d+(?:\.\d+)?", last)
        if nums and ("=" in last or "answer" in last.lower()):
            return dict(branch="last-line", value=float(nums[-1]), capture=last[:120],
                        last_line_note="末行数字=%s" % nums)
        return dict(branch="last-line-no-digit", value=None, capture=last[:120],
                    last_line_note="末行无数字或缺等号/answer")
    if steps:
        return dict(branch="last-rhs", value=steps[-1]["v"], capture="steps[-1] 第%d行" % steps[-1]["line"],
                    step_line=steps[-1]["line"])
    return dict(branch="none", value=None, capture="")


def text_num_lines(text, target):
    if target is None:
        return None, []
    g = round(float(target), 6)
    hits = []
    for i, ln in enumerate(text.split("\n"), 1):
        for x in re.findall(D, ln):
            x = x.replace("$", "").replace(",", "")
            try:
                v = round(float(x), 6)
            except ValueError:
                continue
            if abs(v - g) <= 1e-6:
                hits.append(i)
                break
    return g is not None, hits


def main():
    v3 = {}
    with open(os.path.join(REPORTS, "p761_value_points.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            v3[d["qid"]] = d
    chains = {}
    with open(os.path.join(REPORTS, "p514_chains.jsonl"), encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            chains[d["qid"]] = d["text"]

    records = []
    for k in range(20):
        text = chains[k]
        steps = model_steps(text)
        tr = trace_final(text, steps)
        rec = v3[k]
        disk_model = rec["model_final"]
        disk_method = rec["model_final_method"]

        _, hit_lines = text_num_lines(text, disk_model)
        nonempty = [i for i, ln in enumerate(text.split("\n"), 1) if ln.strip()]
        last_line_no = nonempty[-1] if nonempty else 0
        location = "last_line" if last_line_no in hit_lines else ("middle" if hit_lines else "absent")

        old_last_value = tr["value"]  # 复刻规则在 v4 旧链上的输出
        old_last_line = [x for x in text.split("\n") if x.strip()][-1] if text.strip() else ""

        flags = []
        # 载体边界：disk_model 来自 v3 新链（正文未回存）；旧链复刻只验证规则行为，不能反推 v3 成因。
        if disk_model is not None and location == "absent":
            flags.append("disk_absent_in_old_chain")
        if tr["branch"] == "marked" and disk_model is not None and tr["value"] is not None \
                and abs(tr["value"] - disk_model) > 1e-6:
            flags.append("marked_value_mismatch")
        if tr["branch"] == "last-line-no-digit" and disk_model is not None:
            flags.append("last_line_no_digit")
        if disk_method != tr["branch"] and not (disk_method == "marked" and tr["branch"] == "marked"):
            flags.append("method_mismatch")

        # 归因分层（观察分类，不等于错因）：
        #   rule_reproducible   旧链复刻值即规则缺陷产物（norm 折叠换行 / 千分位分词），规则层可复现
        #   v3_unobservable     旧链另有末值，disk 值差异来自 v3 新链，正文未回存不可观测
        #   method_label_jitter 路径标签不一致但两值一致，属 method 标注随清洗顺序抖动
        if disk_model is not None and old_last_value is not None \
                and abs(old_last_value - disk_model) > 1e-6:
            # 复刻值是规则缺陷产物：末行被 norm 折叠成整段，末值取整段末尾数字的千分位段
            if old_last_value == 0.0:
                flags.append("rule_reproducible_000")
            else:
                flags.append("v3_unobservable")
        elif disk_model is not None and old_last_value is not None \
                and abs(old_last_value - disk_model) <= 1e-6 and "method_mismatch" in flags:
            flags.append("method_label_jitter")

        # 规则缺陷复现：复刻值为 0.0，且旧链末行末尾数字段不是 0（norm 折叠换行吞掉末行定位，
        # 千分位逗号剥成空格后取整段末尾段 000 -> 0.0）；此 0.0 非链内真有值。
        if old_last_value == 0.0:
            tail_nums = re.findall(r"\d+(?:\.\d+)?", old_last_line)
            if not tail_nums or tail_nums[-1] != "0":
                flags.append("rule_defect_zero")

        records.append({
            "qid": k,
            "label": rec["label"],
            "v4_label": rec["v4_label"],
            "gold": rec["gold_final"],
            "disk_model": disk_model,
            "disk_method": disk_method,
            "old_chain_last_value": old_last_value,
            "old_chain_last_line": old_last_line[:160],
            "rerun_branch": tr["branch"],
            "rerun_value": tr["value"],
            "capture": tr.get("capture", ""),
            "mark_branch": tr.get("mark_branch"),
            "hit_lines": hit_lines,
            "location": location,
            "last_line_no": last_line_no,
            "steps_n": len(steps),
            "flags": flags,
        })

    flag_counter = {}
    for r in records:
        for f in r["flags"]:
            flag_counter[f] = flag_counter.get(f, 0) + 1

    out = {
        "rule": "溯源只记录抽取路径与命中位置，不下对错结论；数值容差 1e-6；steps 由 CHAIN 现场重抽。",
        "carrier_boundary": "disk_model 来自 v3 新链（正文未回存）；现存 p514 text 是 v4 旧链，旧链复刻只验证规则行为，旧链缺席不能升格为 v3 抽取幻觉。",
        "anchors": {"questions": 20, "carrier": "p761 v3 / p514 chains"},
        "flag_counter": flag_counter,
        "records": records,
    }
    json.dump(out, open(os.path.join(BASE, "p839_final_trace.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    print("flag_counter:", flag_counter)
    for r in records:
        print("q%d [%s/%s] gold=%s disk=%s/%s old=%s/%s loc=%s flags=%s" % (
            r["qid"], r["label"], r["v4_label"], r["gold"], r["disk_model"], r["disk_method"],
            r["old_chain_last_value"], r["rerun_branch"], r["location"], r["flags"]))


if __name__ == "__main__":
    main()
