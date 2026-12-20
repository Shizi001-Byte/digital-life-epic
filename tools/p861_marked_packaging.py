# p861 marked 路径 13 道答案句 raw 包装痕迹台账（纯本地静态，不加载模型）
# 背景：860 已把兜底 last-line 6 道包装形态与取值来源补齐；本轮对称补 marked 侧——
# 答案句位置形态、raw 包装符号分层（答案句行 / boxed 行 / 整链）、捕获值形态、清洗解析与落盘 mf 对账。
# 命中归属沿用 856 结论（13 道全走 answer_is，boxed 壳在 cleaned 上恒不命中，PIT-1866②）；本轮不重判归属，只记 raw 包装事实。
# 复刻 latex_clean / norm_final 与上游 p762_collect_v4.py 一致；正则只抓宽松串 NUM，解析与形态判定放代码侧（PIT-1852）。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(RG, "p514_chains.jsonl")
P762 = os.path.join(RG, "p762_value_points.jsonl")

NUM = r"[\d,./-]+"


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


def parse_num(v):
    if v is None:
        return None
    v = v.strip().replace(",", "")
    if "/" in v:
        return None
    try:
        return float(v)
    except ValueError:
        return None


def marks(line):
    return {
        "dollar": "$" in line,
        "percent": "%" in line,
        "comma": bool(re.search(r"\d,\d", line)),
        "boxed": "\\boxed" in line,
        "fence": "\\[" in line or "\\(" in line,
        "hash": "####" in line,
        "text": "\\text" in line,
    }


def answer_is_lines(lines):
    return [x for x in lines if "answer is" in x.lower()]


def tail_of(ans_line):
    # 取最后一个 answer is 之后的段；句内答案值只在这段上判定（前句叙述量不混入）
    low = ans_line.lower()
    i = low.rfind("answer is")
    return ans_line[i + len("answer is"):] if i >= 0 else ans_line


def last_num_str(seg):
    cands = [m.group(0) for m in re.finditer(NUM, seg) if re.search(r"\d", m.group(0))]
    return cands[-1] if cands else None


def capture_form(tail, num_str):
    if num_str is None:
        return "none_inline"
    if "/" in num_str:
        return "fraction"
    if "%" in tail:
        return "percent"
    if "$" in tail:
        return "dollar_wrapped"
    if re.search(r"\(\s*$", tail) or re.search(r"\(\s*\\", tail):
        return "parenthesized"
    return "plain"


def answer_kind(tail, num_str):
    if num_str is None:
        return "trailing_colon" if tail.rstrip().endswith(":") else "none_inline"
    if re.search(r"[a-z]\s*$", tail) and "$" in tail:
        return "wrapped_unit"
    return "inline_value"


def main():
    chains = {json.loads(l)["qid"]: json.loads(l)["text"] for l in open(CHAINS)}
    rows = []
    for line in open(P762):
        d = json.loads(line)
        qid = d["qid"]
        mth = d["model_final_method"]
        if not mth.startswith("marked"):
            continue  # fraction(q11) 与 last-line 6 道不在本台账
        raw = chains[qid]
        lines = [x for x in raw.split("\n") if x.strip()]
        alines = answer_is_lines(lines)
        ans_line = alines[-1] if alines else ""
        tail = tail_of(ans_line)
        boxed_lines = [x for x in lines if "\\boxed" in x]
        boxed_line = boxed_lines[-1] if boxed_lines else ""
        num_str = last_num_str(tail) if ans_line else None
        cap_val = parse_num(num_str)
        mf = d["model_final"]
        mf_match = (cap_val == mf) if cap_val is not None and mf is not None else None
        rows.append({
            "qid": qid, "method_label": mth, "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "n_vp": d["n_vp"],
            "answer_line": ans_line, "tail": tail,
            "boxed_line": boxed_line,
            "ans_kind": answer_kind(tail, num_str),
            "answer_num_str": num_str, "capture_val": cap_val,
            "capture_form": capture_form(tail, num_str),
            "mf_match_capture": mf_match,
            "marks_answer": marks(tail),
            "marks_boxed": marks(boxed_line),
            "marks_all": marks(raw),
        })
    rows.sort(key=lambda r: r["qid"])

    form_counter, kind_counter = {}, {}
    match_n, mismatch = 0, []
    for r in rows:
        form_counter[r["capture_form"]] = form_counter.get(r["capture_form"], 0) + 1
        kind_counter[r["ans_kind"]] = kind_counter.get(r["ans_kind"], 0) + 1
        if r["mf_match_capture"] is True:
            match_n += 1
        elif r["mf_match_capture"] is False:
            mismatch.append(r["qid"])

    def layer(tag):
        return {
            "dollar": [r["qid"] for r in rows if r["marks_" + tag]["dollar"]],
            "comma": [r["qid"] for r in rows if r["marks_" + tag]["comma"]],
            "percent": [r["qid"] for r in rows if r["marks_" + tag]["percent"]],
            "boxed": [r["qid"] for r in rows if r["marks_" + tag]["boxed"]],
            "fence": [r["qid"] for r in rows if r["marks_" + tag]["fence"]],
            "text": [r["qid"] for r in rows if r["marks_" + tag]["text"]],
            "hash": [r["qid"] for r in rows if r["marks_" + tag]["hash"]],
        }

    out = {
        "n": len(rows),
        "summary": {
            "kind_counter": kind_counter,
            "form_counter": form_counter,
            "capture_match": match_n, "capture_mismatch_qids": mismatch,
            "no_inline_value_qids": [r["qid"] for r in rows if r["capture_form"] == "none_inline"],
            "marks_answer": layer("answer"),
            "marks_all": layer("all"),
        },
        "rows": rows,
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p861_marked_packaging.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
