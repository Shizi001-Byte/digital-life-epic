# p857 last-line 回退样本 marked 未命中原因分层（纯本地静态，不加载模型）
# 对称 856（marked 13 道命中类型分层），本轮对 6 道 last-line 回退样本逐正则探测：
#   1) 上游四条 marked 正则（#### / boxed / answer is）在该样本上为何没接住
#   2) 原因分层：no_mark 纯叙述无标记 / phrase_blocked 选项字母括号占位阻断 /
#      phrase_no_num answer is 后无数字 / keyword_only 仅有 answer 无 answer is /
#      hash_present #### 后有数字 / boxed_raw raw 含 boxed 壳
# 规避 PIT-1852：正则只抓宽松串 NUM，解析与阻断判定放代码侧。
# 复刻 latex_clean / norm_final 顺序与上游 p762_collect_v4.py 一致。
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
        return None, "none"
    v = v.strip()
    if "/" in v:
        return None, "fraction"
    vv = v.replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        return float(vv), "numeric"
    except ValueError:
        return None, "unparsable"

def answer_tail(t):
    # 返回 answer is 之后的尾段；无 answer is 返回 None
    low = t.lower()
    idx = low.rfind("answer is")
    if idx < 0:
        return None, -1
    return t[idx + len("answer is"):], idx + len("answer is")

def classify(raw, t):
    low = t.lower()
    hash_present = "####" in t
    boxed_raw = "\\boxed" in raw
    has_phrase = "answer is" in low
    has_keyword = "answer" in low
    tail, tail_idx = answer_tail(t)
    nums = re.findall(NUM, tail) if tail is not None else []
    tail_nums = [n for n in nums if re.search(r"\d", n)]
    blocked = False
    if tail is not None:
        head = tail.strip()
        # 数字前夹选项字母/括号占位：以 ( 开头，或 (b) 形态紧邻数字
        if head.startswith("(") or re.match(r"^\s*[a-zA-Z]\)", head):
            blocked = True
        else:
            m = re.search(NUM, tail)
            if m:
                before = tail[:m.start()]
                if re.search(r"\([a-zA-Z]\)", before) or re.search(r"[a-zA-Z]\)", before):
                    blocked = True
    # 上游顺序：#### 先 -> boxed（cleaned 壳已拆）-> answer is 后
    if hash_present:
        label = "hash_present"
    elif boxed_raw:
        label = "boxed_raw"
    elif has_phrase and blocked:
        label = "phrase_blocked"
    elif has_phrase and not tail_nums:
        label = "phrase_no_num"
    elif has_phrase:
        label = "phrase_num_ok"
    elif has_keyword:
        label = "keyword_only"
    else:
        label = "no_mark"
    return label, {"tail": tail.strip() if tail is not None else None,
                   "tail_nums": tail_nums, "boxed_raw": boxed_raw,
                   "hash_present": hash_present, "has_phrase": has_phrase,
                   "has_keyword": has_keyword, "blocked": blocked}

def main():
    chains = {json.loads(l)["qid"]: json.loads(l)["text"] for l in open(CHAINS)}
    rows = []
    for line in open(P762):
        d = json.loads(line)
        if d["model_final_method"] != "last-line":
            continue
        qid = d["qid"]
        raw = chains[qid]
        t = norm_final(raw)
        label, probe = classify(raw, t)
        last_lines = [x for x in raw.split("\n") if x.strip()]
        last = last_lines[-1] if last_lines else ""
        # 末行最右宽松串（代码侧）
        right = None
        rm = None
        for m in re.finditer(NUM, last):
            if re.search(r"\d", m.group(0)):
                right, rm = m.group(0), m.start()
        right_val, _ = parse_num(right)
        mf = d["model_final"]
        agree = (right_val == mf) if right_val is not None and mf is not None else (right_val is None and mf is None)
        rows.append({
            "qid": qid, "method": d["model_final_method"], "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "label": label, "last_line": last[:140],
            "rightmost_num": right, "rightmost_value": right_val, "agree_mf": agree,
            "probe": probe,
        })
    rows.sort(key=lambda r: r["qid"])
    counter = {}
    agree_yes = 0
    for r in rows:
        counter[r["label"]] = counter.get(r["label"], 0) + 1
        agree_yes += 1 if r["agree_mf"] else 0
    out = {"n_lastline": len(rows), "summary": {
        "label_counter": counter, "agree_mf": agree_yes,
        "blocked_qids": [r["qid"] for r in rows if r["label"] == "phrase_blocked"],
        "nomark_qids": [r["qid"] for r in rows if r["label"] == "no_mark"],
    }, "rows": rows}
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p857_lastline_markmiss_layer.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    for r in rows:
        print(r["qid"], r["label"], "right=", r["rightmost_num"], "mf=", r["mf"],
              "agree=", r["agree_mf"], "probe=", r["probe"]["tail"])

if __name__ == "__main__":
    main()
