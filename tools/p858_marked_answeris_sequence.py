# p858 marked 13 道 answer is 候选数值序列分层（纯本地静态，不加载模型）
# 对称 856（只取 rfind 末候选）：本轮枚举每道 marked 样本中 "answer is" 的全部出现位置，
# 取其后第一个宽松数字串，代码侧解析成数值，形成候选值序列，检验 rfind 末候选策略内部有无翻转。
# 分层：single 仅一次 / all_same 多次复读同值 / tail_recovers 前段有异值、末段同 mf /
#       tail_wrong 前段有同 mf、末段却不同（rfind 取错的危险形态）/ other 其余。
# 规避 PIT-1852：正则只抓宽松串 NUM，解析与序列判定放代码侧。
# 复刻 latex_clean / norm_final 顺序，与上游 p762_collect_v4.py 一致。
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
    v = v.strip()
    if "/" in v:
        return None  # 分数形态单列，本轮不并入数值比对
    vv = v.replace("$", "").replace(",", "").replace("%", "").strip()
    try:
        return float(vv)
    except ValueError:
        return None


def occ_positions(t):
    # 枚举所有 "answer is" 起始位置（大小写不敏感）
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


def candidates(t):
    # 每个 answer is 之后到下一个 answer is 之前的片段，取第一个带数字的宽松串
    pos = occ_positions(t)
    vals, raws = [], []
    for k, p in enumerate(pos):
        start = p + len("answer is")
        end = pos[k + 1] if k + 1 < len(pos) else len(t)
        seg = t[start:end]
        seg_num = None
        for m in re.finditer(NUM, seg):
            if re.search(r"\d", m.group(0)):
                seg_num = m.group(0)
                break
        vals.append(parse_num(seg_num))
        raws.append(seg_num)
    return pos, raws, vals


def classify(vals, mf):
    n = len(vals)
    if n == 0:
        return "no_occ", 0
    parsed = [v for v in vals if v is not None]
    if n == 1:
        return "single", n
    same = len(set(parsed)) == 1
    last = vals[-1]
    if same:
        return "all_same", n
    # 末处是否同 mf
    last_mf = (last == mf) if last is not None and mf is not None else False
    first_has_mf = any(v == mf for v in vals[:-1])
    if last_mf and not first_has_mf:
        return "tail_recovers", n
    if (not last_mf) and first_has_mf:
        return "tail_wrong", n
    return "other", n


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
        pos, raws, vals = candidates(t)
        mf = d["model_final"]
        kind, n = classify(vals, mf)
        nonlast_diff = [
            k for k, v in enumerate(vals[:-1]) if v is not None and mf is not None and v != mf
        ]
        rows.append({
            "qid": qid, "method": d["model_final_method"], "mf": mf, "gold": d["gold_final"],
            "v4_label": d["v4_label"], "n_occ": n, "kind": kind,
            "cand_raws": raws, "cand_vals": vals,
            "last_equals_mf": (vals[-1] == mf) if vals and vals[-1] is not None and mf is not None else None,
            "nonlast_diff_idx": nonlast_diff,
        })
    rows.sort(key=lambda r: r["qid"])
    counter = {}
    for r in rows:
        counter[r["kind"]] = counter.get(r["kind"], 0) + 1
    out = {"n_marked": len(rows), "summary": {
        "kind_counter": counter,
        "tail_wrong_qids": [r["qid"] for r in rows if r["kind"] == "tail_wrong"],
        "tail_recovers_qids": [r["qid"] for r in rows if r["kind"] == "tail_recovers"],
        "all_same_qids": [r["qid"] for r in rows if r["kind"] == "all_same"],
        "single_qids": [r["qid"] for r in rows if r["kind"] == "single"],
        "nonlast_diff_total": sum(len(r["nonlast_diff_idx"]) for r in rows),
    }, "rows": rows}
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "p858_marked_answeris_sequence.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out["summary"], ensure_ascii=False, indent=2))
    for r in rows:
        print(r["qid"], r["kind"], "n=", r["n_occ"], "mf=", r["mf"],
              "vals=", r["cand_vals"], "nonlast_diff=", r["nonlast_diff_idx"])


if __name__ == "__main__":
    main()
