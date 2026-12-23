# p925 题内三线索排序一致性（Kendall W 协调系数）静态普查（题级，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性」。
#   919 已做题内配对 Spearman（两两秩相关）；本轮补三方一致性汇总口径 Kendall W：
#   把三线索看作 m=3 名评定者对 k 个步点排序，W 度量三条线索排序是否同向（0=不一致，1=完全一致）。
#   强共线前提下预期 W 高；若 W 不高，说明三线索排序分歧（dlp 错位已知），与 874/919 互证。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三槽都有限才纳入该点；逐线索取有限序列（原始值，秩对线性缩放不变）。
#   平均秩：并列取平均秩；Kendall W（并列校正）：
#     R_j=三评定者在对象 j 上秩和；T=Σ评定者 Σ(t^3-t)/12。
#     W=[12ΣR_j²-3m²k(k+1)²]/[m²(k³-k)-m·T]，m=3，k=步点数；den<=EPS 记 None。
#   三对 Spearman rho（并列平均秩后 Pearson）作对照，门槛 n>=3。
#   题级按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   跨载体按 qid 配对各特征数值相等数（容差 1e-12）。
# 不扫阈值、不做显著性推断；非有限跳过；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import math
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
PAIRS = [("ent", "top1_p"), ("ent", "digit_lp_mean"), ("top1_p", "digit_lp_mean")]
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


def mean(xs):
    return sum(xs) / len(xs)


def ranks_average(vals):
    k = len(vals)
    order = sorted(range(k), key=lambda i: vals[i])
    r = [0.0] * k
    i = 0
    while i < k:
        j = i
        while j + 1 < k and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for t in range(i, j + 1):
            r[order[t]] = avg
        i = j + 1
    return r


def kendall_w(rows):
    m = len(rows)
    k = len(rows[0])
    if k < 3:
        return None
    R = [0.0] * k
    T = 0.0
    for row in rows:
        r = ranks_average(row)
        for j in range(k):
            R[j] += r[j]
        vals = sorted(row)
        i = 0
        while i < k:
            j = i
            while j + 1 < k and vals[j + 1] == vals[i]:
                j += 1
            t = j - i + 1
            T += (t ** 3 - t) / 12.0
            i = j + 1
    sumR2 = sum(v * v for v in R)
    num = 12.0 * sumR2 - 3.0 * m * m * k * (k + 1) ** 2
    den = m * m * (k ** 3 - k) - m * T
    if den <= EPS:
        return None
    return num / den


def spearman(x, y):
    n = len(x)
    if n < 3:
        return None
    rx = ranks_average(x)
    ry = ranks_average(y)
    mx, my = mean(rx), mean(ry)
    cov = sum((rx[i] - mx) * (ry[i] - my) for i in range(n))
    vx = sum((a - mx) ** 2 for a in rx)
    vy = sum((a - my) ** 2 for a in ry)
    if vx <= EPS or vy <= EPS:
        return None
    return cov / math.sqrt(vx * vy)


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


def metric_names():
    names = ["W"]
    for a, b in PAIRS:
        names.append("rho_%s_%s" % (a, b))
    return names


METRICS = metric_names()


def question_features(seq):
    feats = {}
    k = len(seq[CLUES[0]])
    if k >= 3:
        rows = [seq[c] for c in CLUES]
        feats["W"] = kendall_w(rows)
        for a, b in PAIRS:
            feats["rho_%s_%s" % (a, b)] = spearman(seq[a], seq[b])
    else:
        feats["W"] = None
        for a, b in PAIRS:
            feats["rho_%s_%s" % (a, b)] = None
    return feats


def group_stats(by_metric):
    out = {}
    for m in METRICS:
        xb = [v for v in by_metric[m][1] if finite_num(v)]
        xo = [v for v in by_metric[m][0] if finite_num(v)]
        g = {"nB": len(xb), "nO": len(xo), "mean_B": None, "mean_O": None,
             "median_B": None, "median_O": None, "mean_diff": None, "cohens_d": None}
        if xb and xo:
            mb, mo = mean(xb), mean(xo)
            ps = pooled_sd(xb, xo)
            g["mean_B"] = mb
            g["mean_O"] = mo
            g["median_B"] = statistics.median(xb)
            g["median_O"] = statistics.median(xo)
            g["mean_diff"] = mb - mo
            g["cohens_d"] = None if ps is None else (mb - mo) / ps
        out[m] = g
    return out


def analyze(rows):
    qrecs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        vp = [v for v in r.get("vp", []) if finite_num(v.get("line")) and finite_num(v.get("tok"))]
        vp.sort(key=lambda v: (v["line"], v["tok"]))
        seq = {c: [] for c in CLUES}
        for v in vp:
            vals = [v.get(c) for c in CLUES]
            if all(finite_num(x) for x in vals):
                for c, x in zip(CLUES, vals):
                    seq[c].append(x)
        qrecs.append({"qid": r["qid"], "label": code, "seq": seq})
    out = {"n_q": len(qrecs), "per_q": [], "group": None}
    by_metric = {m: {1: [], 0: []} for m in METRICS}
    for q in qrecs:
        feats = question_features(q["seq"])
        rec = {"qid": q["qid"], "label": q["label"],
               "n": {c: len(q["seq"][c]) for c in CLUES}, **feats}
        out["per_q"].append(rec)
        for m in METRICS:
            if finite_num(feats[m]):
                by_metric[m][q["label"]].append(feats[m])
    out["group"] = group_stats(by_metric)
    return out


def main():
    result = {"carriers": {}}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        result["carriers"][tag] = analyze(rows)
    cross = {m: {"paired": 0, "equal": 0} for m in METRICS}
    p1 = {x["qid"]: x for x in result["carriers"]["p761"]["per_q"]}
    p2 = {x["qid"]: x for x in result["carriers"]["p762"]["per_q"]}
    for qid in p1:
        if qid not in p2:
            continue
        for m in METRICS:
            a, b = p1[qid].get(m), p2[qid].get(m)
            if finite_num(a) and finite_num(b):
                cross[m]["paired"] += 1
                if abs(a - b) <= EPS:
                    cross[m]["equal"] += 1
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p925_kendall_w_consistency.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    for tag in result["carriers"]:
        L = result["carriers"][tag]
        print("\n==", tag, "== n_q:", L["n_q"])
        for m in METRICS:
            g = L["group"][m]
            print("  %s B=%s O=%s d=%s" % (
                m,
                None if g["median_B"] is None else round(g["median_B"], 3),
                None if g["median_O"] is None else round(g["median_O"], 3),
                None if g["cohens_d"] is None else round(g["cohens_d"], 3)))


if __name__ == "__main__":
    main()
