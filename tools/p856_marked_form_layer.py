# p856 marked 分支命中正则类型分层 + 候选解析形态分层（纯本地静态，不加载模型）
# 对称 854（marked 末候选位置）/ 855（last-line 兜底取值），本轮补 marked 路径：
#   1) 13 道 marked 各被哪一类上游正则命中（#### / boxed / answer_is）
#   2) 候选串形态（裸整数/小数/千分位/百分号/分数/带单位/夹选项字母/复读双现）
#   3) 候选解析值 = 落盘 model_final 是否一致；候选在折叠串中的位置
# 规避 PIT-1852：正则只抓宽松串 NUM，负号/小数/分数/单位解析放代码侧。
# 复刻 latex_clean / norm_final 顺序与上游 p762_collect_v4.py 一致。
import os, sys, json, re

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

def clean_num_core(v):
    # 代码侧解析：剥 $ / 逗号 / %；分数含 / 不上数值；返回 (value, kind)
    v = v.strip()
    if "/" in v:
        return None, "fraction"
    vv = v.replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        return float(vv), "numeric"
    except ValueError:
        return None, "unparsable"

def form_of(v):
    tags = []
    if "," in v:
        tags.append("comma")
    if "%" in v:
        tags.append("percent")
    if "/" in v:
        tags.append("fraction")
    if re.search(r"[a-zA-Z]", v):
        tags.append("has_letter")
    if re.search(r"\([a-zA-Z]\)", v):
        tags.append("option_letter")
    if not tags:
        tags.append("plain")
    return "+".join(tags)

def probe_answer_is(t):
    # 代码侧找 answer is 子串（前缀 correct 可选），抓其后第一个宽松串；返回 (cand, pos)
    low = t.lower()
    idx = low.rfind("answer is")
    if idx < 0:
        return None, -1
    tail = t[idx:]
    m = re.search(NUM, tail)
    if not m:
        return None, idx
    return m.group(0), idx + m.start()

def probe_hash(t):
    m = re.search(r"####\s*" + NUM, t)
    if not m:
        return None, -1
    seg = m.group(0)
    cand = re.search(NUM, seg)
    return cand.group(0), m.start()

def probe_boxed_cleaned(t):
    # 上游 boxed 正则在 norm_final 后的 cleaned 文本上跑；latex_clean 已拆壳，壳恒不在
    return "\\boxed" in t

def main():
    chains = {json.loads(l)["qid"]: json.loads(l)["text"] for l in open(CHAINS)}
    rows = []
    for line in open(P762):
        d = json.loads(line)
        if d["model_final_method"] != "marked":
            continue
        qid = d["qid"]
        raw = chains[qid]
        t = norm_final(raw)
        # 四类命中探测（代码侧判前缀，宽松串抓候选）
        h_cand, h_pos = probe_hash(t)
        b_shell_cleaned = probe_boxed_cleaned(t)
        b_raw = "\\boxed" in raw
        a_cand, a_pos = probe_answer_is(t)
        # 上游顺序：#### 先 -> boxed 壳正则（cleaned 上跑，壳已拆恒不命中）-> answer_is 后
        if h_cand is not None:
            hit, cand, pos = "hash", h_cand, h_pos
        elif b_shell_cleaned:
            hit, cand, pos = "boxed", None, -1
        elif a_cand is not None:
            hit, cand, pos = "answer_is", a_cand, a_pos
        else:
            hit, cand, pos = "none", None, -1
        value, kind = clean_num_core(cand) if cand is not None else (None, "none")
        mf = d["model_final"]
        agree = (value == mf) if value is not None and mf is not None else (value is None and mf is None)
        rel = round(pos / len(t), 4) if pos >= 0 else -1
        # 候选复读双现：宽松串在 t 中出现次数
        dup = len(re.findall(NUM, t)) if cand is not None else 0
        rows.append({
            "qid": qid, "method": d["model_final_method"], "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "hit": hit, "cand": cand, "form": form_of(cand) if cand else "-",
            "value": value, "kind": kind, "agree_mf": agree, "pos": pos, "rel_pos": rel,
            "boxed_raw": b_raw, "boxed_shell_in_cleaned": b_shell_cleaned,
            "tail_nums": dup, "t_len": len(t),
        })
    rows.sort(key=lambda r: r["qid"])
    out = {"n_marked": len(rows), "rows": rows}
    # 汇总
    hit_counter = {}
    form_counter = {}
    agree_yes = 0
    for r in rows:
        hit_counter[r["hit"]] = hit_counter.get(r["hit"], 0) + 1
        form_counter[r["form"]] = form_counter.get(r["form"], 0) + 1
        agree_yes += 1 if r["agree_mf"] else 0
    out["summary"] = {
        "hit_counter": hit_counter, "form_counter": form_counter,
        "agree_mf": agree_yes, "boxed_raw_qids": [r["qid"] for r in rows if r["boxed_raw"]],
        "boxed_shell_cleaned_qids": [r["qid"] for r in rows if r["boxed_shell_in_cleaned"]],
        "disagree": [{"qid": r["qid"], "value": r["value"], "mf": r["mf"], "cand": r["cand"]} for r in rows if not r["agree_mf"]],
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p856_marked_form_layer.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    for r in rows:
        print(r["qid"], r["hit"], r["form"], "cand=", r["cand"], "val=", r["value"], "mf=", r["mf"],
              "agree=", r["agree_mf"], "rel=", r["rel_pos"], "boxed_raw=", r["boxed_raw"])

if __name__ == "__main__":
    main()
