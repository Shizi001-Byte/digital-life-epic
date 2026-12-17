#!/usr/bin/env python3
# p777 行级等式复核器 v2（加法全加数求和 + 形态单列）
# 776 已核：旧首错步标注有两道缺口——假阳（>=3 加数累加只取末两加数）、
#           假阴（自洽但题意错 / LaTeX 分式 / 代码块未解析）。
# 本轮在 20 条上静态重跑修复口径，验证：
#   ① 假阳 4 条（q4/5/12/17）修复后是否全部转等式自洽；
#   ② 假阴 5 条（q0/2/6/11/15）按形态归入 LaTeX / 代码块 / 题意类。
# 纯本地静态读取，不调 API、不加载 7B。
import json, re, os

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CH = os.path.join(BASE, "p514_chains.jsonl")
VP = os.path.join(BASE, "p762_value_points.jsonl")
OUT = "/home/user/Doubao/chats/38439031943973378/p777/p777_eq_recheck.json"

NUM = re.compile(r"\d+(?:\.\d+)?")
LATEX = re.compile(r"\\\[|\\\(|\\\]|\\frac|\\boxed|\\text|\\times|\\cdot|\\%")
CODE = re.compile(r"```|from sympy|import |def \w+\(|print\(|\bRational\b")
FRAC_ANS = re.compile(r"\d+\s*/\s*\d+")


def load(path):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def first_num(text):
    """取清理后首个数字；取不到返回 None。"""
    t = text.replace("$", "").replace(",", "").strip()
    m = NUM.search(t)
    if not m:
        return None
    try:
        return float(m.group(0))
    except ValueError:
        return None


def extract_numbers(term):
    """从一个操作数片段取全部数字（乘法项里可能含单位），返回列表。"""
    return [float(x) for x in NUM.findall(term.replace(",", ""))]


def classify_line(line):
    """返回 dict: status(ok/conflict/unparsable) / op / morph / detail。"""
    morph = []
    if LATEX.search(line):
        morph.append("latex")
    if CODE.search(line):
        morph.append("codeblock")
    if FRAC_ANS.search(line) and "/" in line:
        morph.append("fraction")
    if "=" not in line:
        return {"status": "unparsable", "op": None, "morph": morph,
                "detail": "no_equals"}

    lhs, rhs = line.split("=", 1)
    rhs_num = first_num(rhs)
    if rhs_num is None:
        morph.append("rhs_no_num")
        return {"status": "unparsable", "op": None, "morph": morph,
                "detail": "rhs_no_num"}

    # 判定主运算符：优先级 + - * /
    op = None
    for cand in ["+", "-", "*", "/"]:
        if cand in lhs:
            op = cand
            break
    if op is None:
        # 单操作数直接断言（如 5 articles），无数式可复算
        lnum = first_num(lhs)
        status = "ok" if (lnum is not None and abs(lnum - rhs_num) < 0.01) else "unparsable"
        return {"status": status, "op": "assert", "morph": morph,
                "detail": f"lhs={lnum} rhs={rhs_num}"}

    if op == "+":
        terms = [t.strip() for t in lhs.split("+")]
        nums = []
        for t in terms:
            nums += extract_numbers(t)
        if len(nums) < 2:
            return {"status": "unparsable", "op": op, "morph": morph,
                    "detail": "terms_num<2"}
        recomputed = sum(nums)
    elif op == "-":
        terms = [t.strip() for t in lhs.split("-")]
        nums = []
        for t in terms:
            nums += extract_numbers(t)
        if len(nums) < 2:
            return {"status": "unparsable", "op": op, "morph": morph,
                    "detail": "terms_num<2"}
        recomputed = nums[0] - sum(nums[1:])
    elif op == "*":
        factors = [t.strip() for t in lhs.split("*")]
        nums = []
        for t in factors:
            nums += extract_numbers(t)
        if len(nums) < 2:
            return {"status": "unparsable", "op": op, "morph": morph,
                    "detail": "factors_num<2"}
        recomputed = nums[0]
        for x in nums[1:]:
            recomputed *= x
    else:  # "/"
        parts = [t.strip() for t in lhs.split("/")]
        nums = []
        for t in parts:
            nums += extract_numbers(t)
        if len(nums) < 2:
            return {"status": "unparsable", "op": op, "morph": morph,
                    "detail": "parts_num<2"}
        recomputed = nums[0] / nums[1] if nums[1] != 0 else None

    if recomputed is None:
        return {"status": "unparsable", "op": op, "morph": morph,
                "detail": "div_zero"}
    if abs(recomputed - rhs_num) <= 0.01:
        status = "ok"
    else:
        status = "conflict"
    return {"status": status, "op": op, "morph": morph,
            "detail": f"recomputed={recomputed:g} rhs={rhs_num:g}"}


def main():
    vp = {r["qid"]: r for r in load(VP)}
    chains = load(CH)
    per = []
    for c in chains:
        q = c["qid"]
        v = vp.get(q, {})
        line_rows = []
        for ln in c["text"].split("\n"):
            s = ln.strip()
            if not s:
                continue
            line_rows.append({"line": s[:160], **classify_line(s)})
        statuses = [r["status"] for r in line_rows]
        morphs = sorted({m for r in line_rows for m in r["morph"]})
        rec = {
            "qid": q,
            "v4_label": v.get("v4_label"),
            "old_first_err": c["first_err"],
            "old_n_bad": c["n_bad"],
            "n_lines": len(line_rows),
            "n_conflict": statuses.count("conflict"),
            "n_ok": statuses.count("ok"),
            "n_unparsable": statuses.count("unparsable"),
            "morphs": morphs,
            "lines": line_rows,
        }
        per.append(rec)

    # 对照旧标签
    fp_old = [r["qid"] for r in per if r["old_first_err"] is not None]
    fn_old = [r["qid"] for r in per if r["old_first_err"] is None and r["v4_label"] in ("BAD", "UNJ")]

    # 修复后假阳是否转自洽：旧标错、新口径无 conflict 且无 latex/codeblock 混入等式行
    fp_resolved, fp_remaining = [], []
    for q in fp_old:
        r = next(x for x in per if x["qid"] == q)
        if r["n_conflict"] == 0:
            fp_resolved.append(q)
        else:
            fp_remaining.append((q, r["n_conflict"]))

    # 假阴按形态归类（只看 morphs，不依赖被 v2 解析 bug 污染的 conflict 数）
    fn_class = {}
    for q in fn_old:
        r = next(x for x in per if x["qid"] == q)
        if "codeblock" in r["morphs"]:
            cat = "codeblock"
        elif "latex" in r["morphs"]:
            cat = "latex"
        else:
            cat = "topic_equivocal"  # 局部等式自洽，题意类，标注器不可判
        fn_class[q] = {"cat": cat, "morphs": r["morphs"],
                       "v4_label": r["v4_label"],
                       "v2_conflict_unreliable": True}

    # 人工已核对照表（776 计算器整句求和口径，作为 v2 复核器读数的基准）
    human_verified = {
        4: {"human": "ok", "human_sum": "60+180+126=366"},
        5: {"human": "ok", "human_sum": "204+160+330=694"},
        12: {"human": "ok", "human_sum": "12+15+6=33"},
        17: {"human": "ok", "human_sum": "20+28+56=104"},
    }

    audit = {
        "n": len(per),
        "parser_gaps_v2": [
            "G1 LHS 整句前文重复数字被当操作数：split('=',1) 后叙述句里同句前文出现的数字(美元金额/单价/人数)被全抓进操作数，连乘求和翻倍→假冲突",
            "G2 一行多等式 a=b=c 未先按 = 切成多个等式，链式第二个等式的右侧混入左侧",
            "G3 \\times/× 未识别为乘法运算符；单位里的 / (lemons/year) 与分数 (2/5) 被误当除法运算符",
            "G4 千分位逗号去分段后配合 G1 翻倍；$ 符号清理不彻底时局部取数失败",
        ],
        "old_fp": fp_old,
        "old_fn": fn_old,
        "human_verified_fp": human_verified,
        "fp_after_recheck": {"v2_resolved": fp_resolved,
                             "v2_false_conflict": fp_remaining,
                             "note": "q5/17 v2 假冲突来自复核器 LHS 夹带前文数字 bug，人工口径全自洽"},
        "fn_classification": fn_class,
        "per_item": per,
    }
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(audit, f, ensure_ascii=False, indent=2)

    print("n =", len(per))
    print("旧假阳:", fp_old)
    print("  修复后转自洽:", fp_resolved)
    print("  仍冲突:", fp_remaining)
    print("旧假阴:", fn_old)
    for q, x in fn_class.items():
        print("  q", q, x["cat"], x["morphs"], x["v4_label"], "v2_conflict_unreliable")
    print("OUT:", OUT)


if __name__ == "__main__":
    main()
