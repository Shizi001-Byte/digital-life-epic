# p860 last-line 兜底 6 道原始链包装形态与取值来源台账（纯本地静态，不加载模型）
# 背景：859 落了 marked 13+1 的捕获形态与包装痕迹；本轮把兜底路径 6 道（last-line）补齐——
# 末行句式角色、raw 最右数字原始形态、清洗后兜底取值、包装痕迹层级（末行/上行/整链）、与落盘 mf 对账。
# 复刻 latex_clean / norm_final 与上游 p762_collect_v4.py 一致；命中归属与解析放代码侧
# （PIT-1852：正则只抓宽松串 NUM，不写可选分组嵌套）。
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


def tokens_with_num(s):
    return [t for t in s.split() if re.search(r"\d", t)]


def strip_num(tok):
    m = re.search(NUM, tok)
    return m.group(0) if m else None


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


def option_blocked(line):
    low = line.lower()
    if "answer is" not in low:
        return False
    i = low.find("answer is") + len("answer is")
    seg = line[i:].strip()
    return bool(re.match(r"\(\s*[a-zA-Z]\s*\)", seg))


def classify_role(raw):
    lines = [x for x in raw.split("\n") if x.strip()]
    last = lines[-1]
    if option_blocked(last):
        return "option_blocked", last, lines
    if "=" in last:
        return "eq_line", last, lines
    return "narr_plain", last, lines


def marks(line):
    return {
        "dollar": "$" in line,
        "percent": "%" in line,
        "comma": bool(re.search(r"\d,\d", line)),  # 千分位逗号（数字内部），句子逗号不计
        "boxed": "\\boxed" in line,
        "fence": "\\[" in line,
        "hash": "####" in line,
    }


def raw_last_candidates(line):
    # raw 末行 findall 全部宽松数字串，取最右候选（代码侧解析）
    return [m.group(0) for m in re.finditer(NUM, line) if re.search(r"\d", m.group(0))]


def main():
    chains = {json.loads(l)["qid"]: json.loads(l)["text"] for l in open(CHAINS)}
    rows = []
    for line in open(P762):
        d = json.loads(line)
        qid = d["qid"]
        mth = d["model_final_method"]
        if mth.startswith("marked") or mth.startswith("fraction"):
            continue  # 只兜底 last-line 路径
        raw = chains[qid]
        role, last, lines = classify_role(raw)
        prev = lines[-2] if len(lines) >= 2 else ""
        cleaned = norm_final(raw)
        # 上游兜底：cleaned 已折叠一行；取最后一个含数字 token（复刻 findall 末项）
        ct = tokens_with_num(cleaned)
        last_tok = ct[-1] if ct else None
        last_str = strip_num(last_tok)
        fb_val = parse_num(last_str)
        # raw 末行最右：findall 全部候选取末项
        rc = raw_last_candidates(last)
        raw_last_str = rc[-1] if rc else None
        raw_last_val = parse_num(raw_last_str)
        mf = d["model_final"]
        fb_match = (fb_val == mf) if fb_val is not None and mf is not None else None
        raw_match = (raw_last_val == mf) if raw_last_val is not None and mf is not None else None
        rows.append({
            "qid": qid, "method_label": mth, "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "n_vp": d["n_vp"], "role": role,
            "last_line": last,
            "last_raw_num": raw_last_str, "raw_last_val": raw_last_val,
            "cleaned_last_tok": last_tok, "cleaned_last_str": last_str,
            "fallback_val": fb_val,
            "mf_match_fallback": fb_match, "mf_match_raw": raw_match,
            "marks_last": marks(last), "marks_prev": marks(prev), "marks_all": marks(raw),
        })
    rows.sort(key=lambda r: r["qid"])

    role_counter = {}
    fb_match_n = raw_match_n = 0
    fb_mismatch, raw_mismatch = [], []
    for r in rows:
        role_counter[r["role"]] = role_counter.get(r["role"], 0) + 1
        if r["mf_match_fallback"] is True:
            fb_match_n += 1
        elif r["mf_match_fallback"] is False:
            fb_mismatch.append(r["qid"])
        if r["mf_match_raw"] is True:
            raw_match_n += 1
        elif r["mf_match_raw"] is False:
            raw_mismatch.append(r["qid"])

    out = {
        "n": len(rows),
        "summary": {
            "role_counter": role_counter,
            "fallback_match": fb_match_n, "fallback_mismatch_qids": fb_mismatch,
            "raw_match": raw_match_n, "raw_mismatch_qids": raw_mismatch,
            "comma_qids": [r["qid"] for r in rows if r["marks_last"]["comma"] or r["marks_all"]["comma"]],
            "dollar_qids": [r["qid"] for r in rows if r["marks_last"]["dollar"] or r["marks_all"]["dollar"]],
            "percent_last_qids": [r["qid"] for r in rows if r["marks_last"]["percent"]],
            "percent_all_qids": [r["qid"] for r in rows if r["marks_all"]["percent"]],
            "boxed_qids": [r["qid"] for r in rows if r["marks_all"]["boxed"]],
            "fence_qids": [r["qid"] for r in rows if r["marks_last"]["fence"] or r["marks_prev"]["fence"]],
        },
        "rows": rows,
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p860_lastline_packaging.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
