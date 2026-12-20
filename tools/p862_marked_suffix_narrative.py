# p862 marked 路径 13 道答案句「候选值前后缀 + 前句叙述复述」形态普查（纯本地静态，不加载模型）
# 背景：861 已核答案句数值与包装壳分层；本轮补最后一块排版台账——
#   A 引导词形态（answer is / correct answer is）；
#   B 最后一处候选值壳之后的后缀（none / trailing_period / unit_word / period+unit）；
#   C 答案句内前句叙述段是否已复述末值数值（yes/no，记紧随单位词片段）；
#   另记 tail 段内候选值重复次数，与 858 序列分层对齐。
# 命中归属沿用 856 结论（13 道全走 answer_is）；本轮不重判归属，只记 raw 排版事实。
# 复刻 latex_clean / norm_final 与上游 p762_collect_v4.py 一致；正则只抓宽松串 NUM，解析与形态判定放代码侧（PIT-1852）。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(RG, "p514_chains.jsonl")
P762 = os.path.join(RG, "p762_value_points.jsonl")

NUM = r"[\d,./-]+"
TOL = 1e-6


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


def lead_kind(line):
    low = line.lower()
    if "correct answer is" in low:
        return "correct_answer_is"
    return "answer_is"


def tail_head(ans_line):
    low = ans_line.lower()
    i = low.rfind("answer is")
    if i < 0:
        return ans_line, ""
    head = ans_line[:i]
    tail = ans_line[i + len("answer is"):]
    return head, tail


def num_strings(seg):
    return [m.group(0) for m in re.finditer(NUM, seg) if re.search(r"\d", m.group(0))]


def split_suffix(rest):
    # rest = 最后一处候选值壳之后的剩余字符；闭合 $ 是包装壳符号，先剥掉，不计句读/单位词
    rs = rest.strip().replace("$", " ")
    if not rs.strip():
        return "none", ""
    stripped = rs.strip(" .,:;")
    if not stripped:
        return "trailing_period", ""
    if re.search(r"[a-z]", stripped.lower()):
        # 含字母单位词；区分纯单位词还是句读+单位词
        if re.match(r"^[.,;:]", rs.strip()):
            return "period+unit", stripped
        return "unit_word", stripped
    return "trailing_period", rs.strip()


def unit_after(seg, num_str):
    # 取某 NUM 串之后到句读/行尾的字母片段，作为紧随单位词
    i = seg.find(num_str)
    if i < 0:
        return ""
    after = seg[i + len(num_str):]
    m = re.search(r"[a-zA-Z][a-zA-Z\s\-]*", after)
    return m.group(0).strip() if m else ""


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
        alines = [x for x in lines if "answer is" in x.lower()]
        ans_line = alines[-1] if alines else ""
        head, tail = tail_head(ans_line)
        lead = lead_kind(ans_line)

        tail_strs = num_strings(tail)
        last_str = tail_strs[-1] if tail_strs else None
        cap_val = parse_num(last_str)
        mf = d["model_final"]
        mf_match = (cap_val == mf) if cap_val is not None and mf is not None else None

        # B 后缀：最后一处候选值壳之后
        suffix_kind = "none"
        suffix_unit = ""
        if last_str is not None:
            pos = tail.rfind(last_str)
            rest = tail[pos + len(last_str):]
            suffix_kind, suffix_unit = split_suffix(rest)
        else:
            suffix_kind = "no_inline"

        # C 前句叙述复述：head 段是否已出现 mf 数值
        head_strs = num_strings(head)
        head_hits = []
        for hs in head_strs:
            hv = parse_num(hs)
            if hv is not None and mf is not None and abs(hv - mf) <= TOL:
                head_hits.append({"num_str": hs, "unit": unit_after(head, hs)})
        head_narrates = "yes" if head_hits else "no"

        # tail 段内候选值重复次数（解析 == mf）
        tail_repeat = sum(1 for ts in tail_strs if parse_num(ts) is not None and mf is not None and abs(parse_num(ts) - mf) <= TOL)

        rows.append({
            "qid": qid, "method_label": mth, "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "n_vp": d["n_vp"],
            "lead_kind": lead,
            "answer_line": ans_line, "head": head, "tail": tail,
            "last_num_str": last_str, "capture_val": cap_val, "mf_match_capture": mf_match,
            "suffix_kind": suffix_kind, "suffix_unit": suffix_unit,
            "head_narrates_mf": head_narrates, "head_hits": head_hits,
            "tail_repeat_mf": tail_repeat, "tail_num_strs": tail_strs,
        })

    # 汇总
    lead_counter = {}
    suffix_counter = {}
    head_counter = {"yes": 0, "no": 0}
    repeat_counter = {}
    mismatch = []
    for r in rows:
        lead_counter[r["lead_kind"]] = lead_counter.get(r["lead_kind"], 0) + 1
        suffix_counter[r["suffix_kind"]] = suffix_counter.get(r["suffix_kind"], 0) + 1
        head_counter[r["head_narrates_mf"]] += 1
        repeat_counter[r["tail_repeat_mf"]] = repeat_counter.get(r["tail_repeat_mf"], 0) + 1
        if r["mf_match_capture"] is False:
            mismatch.append(r["qid"])

    summary = {
        "n": len(rows),
        "lead_counter": lead_counter,
        "suffix_counter": suffix_counter,
        "head_narrate_counter": head_counter,
        "tail_repeat_counter": repeat_counter,
        "capture_match": sum(1 for r in rows if r["mf_match_capture"] is True),
        "capture_mismatch_qids": mismatch,
        "head_narrate_qids": [r["qid"] for r in rows if r["head_narrates_mf"] == "yes"],
    }
    out = {"summary": summary, "rows": rows}
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p862_marked_suffix_narrative.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
