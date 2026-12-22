# p919 题内配对线索秩相关逐题稳定性 x 标签分组静态普查（题级 + 混合对照两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制③「6 位硬二值化后共线性导致有效维度不足 2」。
#   874 已在混合层给出三线索相关矩阵与 PCA（首 PC 0.84-0.85、第二 PC 仅 0.23-0.24，有效维度≈2）；
#   886 做了 pooled/between/within 三层相关。本轮换逐题口径：逐题算题内配对 Spearman，
#   看共线关系是在每题内部都稳定成立，还是只在混合层被题间差异撑出来的；按 BAD/OK 分组对照。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 配对：(ent, top1_p)、(ent, dlp)、(top1_p, dlp)。
# 口径：
#   每题 vp 按 (line, tok) 升序；题内 Spearman = 并列平均秩后 Pearson；序列方差 0 记 None。
#   题级：每题 n>=3 个有限对齐点才出该题相关；按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d
#     （pooled sd，nB<2 或 nO<2 记 None）；另报方向一致比例（符号与混合层预期方向相同）。
#   混合对照层：跨全部纳入点算 pooled Spearman（与 886 within 层留对照）。
#   跨载体按 qid 配对题级 Spearman 数值相等数。
# 预期方向（参照 874 混合层符号）：ent-tp 负、ent-dlp 正、tp-dlp 负。
# 不扫阈值、不做显著性推断；非有限跳过；题级 n<4 不出组统计；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
PAIRS = [("ent", "top1_p"), ("ent", "digit_lp_mean"), ("top1_p", "digit_lp_mean")]
# 混合层预期方向：1 正相关，-1 负相关
EXPECT = {("ent", "top1_p"): -1, ("ent", "digit_lp_mean"): 1, ("top1_p", "digit_lp_mean"): -1}
EPS = 1e-12


def load_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def code_label(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def finite_num(x):
    if x is None or isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    if x != x or abs(x) == float("inf"):
        return False
    return True


def rankdata(xs):
    # 并列平均秩，1 起始
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    n = len(xs)
    while i < n:
        j = i
        while j + 1 < n and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(x, y):
    n = len(x)
    if n < 2:
        return None
    mx, my = statistics.mean(x), statistics.mean(y)
    vx = sum((a - mx) ** 2 for a in x)
    vy = sum((b - my) ** 2 for b in y)
    if vx <= EPS or vy <= EPS:
        return None
    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n))
    return cov / (vx * vy) ** 0.5


def spearman(x, y):
    if len(x) < 3:
        return None
    return pearson(rankdata(x), rankdata(y))


def pooled_sd(xb, xo):
    nb, no = len(xb), len(xo)
    if nb < 2 or no < 2:
        return None
    vb = statistics.variance(xb)
    vo = statistics.variance(xo)
    p = ((nb - 1) * vb + (no - 1) * vo) / (nb + no - 2)
    if p <= 0:
        return None
    return p ** 0.5


def group_stats(vals_by_label):
    xb = [v for v in vals_by_label[1] if finite_num(v)]
    xo = [v for v in vals_by_label[0] if finite_num(v)]
    if not xb or not xo:
        return {"nB": len(xb), "nO": len(xo), "mean_B": None, "mean_O": None,
                "median_B": None, "median_O": None,
                "mean_diff": None, "cohens_d": None}
    mb, mo = statistics.mean(xb), statistics.mean(xo)
    ps = pooled_sd(xb, xo)
    d = None if ps is None else (mb - mo) / ps
    return {"nB": len(xb), "nO": len(xo), "mean_B": mb, "mean_O": mo,
            "median_B": statistics.median(xb), "median_O": statistics.median(xo),
            "mean_diff": mb - mo, "cohens_d": d}


def sign_match(rho, expect):
    if rho is None:
        return None
    if abs(rho) <= EPS:
        return None
    return 1 if (rho > 0) == (expect > 0) else 0


def build_qrecs(rows):
    qrecs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        vp = [v for v in r.get("vp", []) if finite_num(v.get("line")) and finite_num(v.get("tok"))]
        vp.sort(key=lambda v: (v["line"], v["tok"]))
        qrecs.append({"qid": r["qid"], "label": code, "vp": vp})
    return qrecs


def pair_series(vp, a, b):
    xs, ys = [], []
    for v in vp:
        va, vb = v.get(a), v.get(b)
        if finite_num(va) and finite_num(vb):
            xs.append(va)
            ys.append(vb)
    return xs, ys


def analyze(rows):
    qrecs = build_qrecs(rows)
    out = {"n_q": len(qrecs), "pairs": {}, "pooled": {}, "per_q": []}
    for (a, b) in PAIRS:
        expect = EXPECT[(a, b)]
        qrhos = {1: [], 0: []}
        per_q = []
        px, py = [], []
        for q in qrecs:
            xs, ys = pair_series(q["vp"], a, b)
            rho = spearman(xs, ys)
            if rho is not None:
                qrhos[q["label"]].append(rho)
                match = sign_match(rho, expect)
                per_q.append({"qid": q["qid"], "label": q["label"], "n": len(xs),
                              "rho": rho, "dir_match": match})
                px.extend(xs)
                py.extend(ys)
            else:
                per_q.append({"qid": q["qid"], "label": q["label"], "n": len(xs),
                              "rho": None, "dir_match": None})
        g = group_stats(qrhos)
        match_b = [p["dir_match"] for p in per_q if p["label"] == 1 and p["dir_match"] is not None]
        match_o = [p["dir_match"] for p in per_q if p["label"] == 0 and p["dir_match"] is not None]
        g["dir_match_B"] = None if not match_b else statistics.mean(match_b)
        g["dir_match_O"] = None if not match_o else statistics.mean(match_o)
        out["pairs"]["%s__%s" % (a, b)] = g
        out["per_q"].append({"pair": "%s__%s" % (a, b), "rows": per_q})
        out["pooled"]["%s__%s" % (a, b)] = spearman(px, py) if len(px) >= 3 else None
    return out


def rows_by_qid(carrier, tag):
    for blk in carrier["per_q"]:
        if blk["pair"] == tag:
            return {r["qid"]: r for r in blk["rows"]}
    return {}


def main():
    result = {"carriers": {}}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        result["carriers"][tag] = analyze(rows)
    # 跨载体配对：按 qid 比对题级 rho 数值相等
    cross = {}
    for (a, b) in PAIRS:
        tag = "%s__%s" % (a, b)
        p1 = rows_by_qid(result["carriers"]["p761"], tag)
        p2 = rows_by_qid(result["carriers"]["p762"], tag)
        eq = 0
        total = 0
        for qid in p1:
            if qid in p2 and p1[qid]["rho"] is not None and p2[qid]["rho"] is not None:
                total += 1
                if abs(p1[qid]["rho"] - p2[qid]["rho"]) <= EPS:
                    eq += 1
        cross[tag] = {"paired": total, "equal": eq}
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p919_withinq_pairwise_spearman.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    print(json.dumps(result["carriers"]["p761"]["pairs"], ensure_ascii=False, indent=1))
    print("p761 pooled", result["carriers"]["p761"]["pooled"])
    print("p762 pooled", result["carriers"]["p762"]["pooled"])
    print("cross", cross)


if __name__ == "__main__":
    main()
