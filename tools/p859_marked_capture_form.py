# p859 marked 捕获值包装形态回放（纯本地静态，不加载模型）
# 背景：856 只分层命中通道（answer_is/hash/boxed 壳）；本轮把四个 marked 通道的捕获值原样抽出，
# 按 plain / fraction / no_capture 分层，并回看 raw 末段包装痕迹（$、%、\boxed），
# 澄清 method 标签 fraction:xxx 的真实归属：它是 answer-is 通道命中后捕获值含斜杠的形态子标签，
# 不是第四种独立兜底路径。对账：捕获末值解析值 = 落盘 model_final；fraction 标签只出现在含斜杠样本。
# 复刻 latex_clean / norm_final 与上游 p762_collect_v4.py 一致；命中位置枚举与捕获解析放代码侧
# （PIT-1852：正则只抓宽松串 NUM，不写可选分组嵌套）。
import os, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CHAINS = os.path.join(RG, "p514_chains.jsonl")
P762 = os.path.join(RG, "p762_value_points.jsonl")

# 宽松数字串：只抓字符类，负号/小数/分数解析在代码侧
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


def occ_positions(t):
    # 枚举所有 "answer is" 起始位置（大小写不敏感），"correct answer is" 子串一并覆盖
    low = t.lower()
    pos = []
    i = 0
    while True:
        j = low.find("answer is", i)
        if j < 0:
            break
        pos.append(j)
        i = j + len("answer is")
    return pos


def scan_marks(t):
    # 代码侧命中归属：#### 通道 > answer_is 通道；boxed 壳在 cleaned 已拆（856 空跑），只记 raw 痕迹。
    # 返回 (通道, 捕获值列表)。宽松串 NUM 抓候选，解析与分数判定放代码侧。
    # 阻断判定复刻 857：answer is 后片段以 (x) 选项字母括号开头，判 phrase_blocked，不计 answer_is 命中。
    hash_hit = []
    for m in re.finditer(r"####\s*(" + NUM + r")", t, re.I):
        hash_hit.append(m.group(1))
    if hash_hit:
        return "hash", hash_hit
    pos = occ_positions(t)
    captured = []
    blocked = False
    for k, p in enumerate(pos):
        start = p + len("answer is")
        end = pos[k + 1] if k + 1 < len(pos) else len(t)
        seg = t[start:end].strip()
        if re.match(r"\(\s*[a-zA-Z]\s*\)", seg):
            blocked = True
            continue
        for m in re.finditer(NUM, seg):
            if re.search(r"\d", m.group(0)):
                captured.append(m.group(0))
                break
    if captured:
        return "answer_is", captured
    return ("phrase_blocked" if blocked else "none"), []


def parse_capture(v):
    # 代码侧解析：无捕获记 no_capture；含斜杠记 None（分数形态）；其余剥逗号转 float；失败 unparsed
    if v is None:
        return None, "no_capture"
    v = v.strip()
    if "/" in v:
        return None, "fraction"
    vv = v.replace(",", "")
    try:
        return float(vv), "plain"
    except ValueError:
        return None, "unparsed"


def raw_tail_marks(raw):
    tail = raw[-160:]
    return {"has_boxed": "\\boxed" in tail, "has_dollar": "$" in tail,
            "has_percent": "%" in tail, "has_code_fence": "```" in tail[-120:]}


def main():
    chains = {json.loads(l)["qid"]: json.loads(l)["text"] for l in open(CHAINS)}
    rows = []
    for line in open(P762):
        d = json.loads(line)
        qid = d["qid"]
        raw = chains[qid]
        t = norm_final(raw)
        hit_chan, captured = scan_marks(t)
        mf = d["model_final"]
        last_cap = captured[-1] if captured else None
        last_val, kind = parse_capture(last_cap)
        # 落盘 method 标签形态
        mth = d["model_final_method"]
        method_frac = mth.startswith("fraction:")
        # 对账：分数样本落盘 mf 应为 None；plain 样本解析值应 = mf
        if kind == "fraction":
            mf_match = (mf is None)
        elif kind == "plain":
            mf_match = (last_val == mf) if last_val is not None and mf is not None else (last_val is None and mf is None)
        else:
            mf_match = None  # no_capture：mf 来自 last-line 兜底，不在本轮捕获对账范围
        rows.append({
            "qid": qid, "method_label": mth, "hit_channel": hit_chan,
            "captured": captured, "capture_kind": kind,
            "parsed_last": last_val, "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "mf_match": mf_match,
            "method_label_fraction": method_frac,
            "tail_marks": raw_tail_marks(raw),
        })
    rows.sort(key=lambda r: r["qid"])

    kind_counter, chan_counter, frac_label_qids, frac_cap_qids = {}, {}, [], []
    for r in rows:
        kind_counter[r["capture_kind"]] = kind_counter.get(r["capture_kind"], 0) + 1
        chan_counter[r["hit_channel"] or "none"] = chan_counter.get(r["hit_channel"] or "none", 0) + 1
        if r["method_label_fraction"]:
            frac_label_qids.append(r["qid"])
        if r["capture_kind"] == "fraction":
            frac_cap_qids.append(r["qid"])
    mismatches = [r["qid"] for r in rows if r["mf_match"] is False]
    # 一致性：method 标 fraction 的样本必须捕获值含斜杠；反之亦然
    label_cap_consistent = set(frac_label_qids) == set(frac_cap_qids)

    out = {
        "n": len(rows),
        "summary": {
            "capture_kind_counter": kind_counter,
            "hit_channel_counter": chan_counter,
            "frac_label_qids": frac_label_qids,
            "frac_capture_qids": frac_cap_qids,
            "label_capture_consistent": label_cap_consistent,
            "mf_mismatch_qids": mismatches,
        },
        "rows": rows,
    }
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p859_marked_capture_form.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    for r in rows:
        print(r["qid"], r["method_label"], r["hit_channel"], r["capture_kind"],
              "cap=", r["captured"], "parsed=", r["parsed_last"], "mf=", r["mf"],
              "match=", r["mf_match"], "tail=", r["tail_marks"])


if __name__ == "__main__":
    main()
