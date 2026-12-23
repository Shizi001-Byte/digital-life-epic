# p923 题内三线索 lag-k（k=1,2,3）自相关与长程记忆静态普查（题级，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性」。
#   887 只做了 lag-1 自相关；本轮把自相关谱补到 lag-1/2/3，看题内线索序列长程依赖性是否
#   随对错标签分组，特异链是否在跨两步、三步上仍留相关结构，弥散链是否滞后即塌。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三槽都有限才纳入该点；逐线索取有限序列（原始值，自相关对线性缩放不变）。
#   lag-k 自相关 = Pearson(x[k:], x[:-k])；n >= k+2 才出（滞后对 n-k >= 2），否则记 None。
#   对照量 step_dma = 相邻步差分均值绝对差（沿用 887）。
#   题级按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   跨载体按 qid 配对各 lag 数值相等数（容差 1e-12）。
# 不扫阈值、不做显著性推断；非有限跳过；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import math
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
LAGS = [1, 2, 3]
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
    xs = list(xs)
    return sum(xs) / len(xs)


def pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx <= EPS or sy <= EPS:
        return None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / (sx * sy)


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
    names = []
    for c in CLUES:
        for k in LAGS:
            names.append("%s_lag%d" % (c, k))
    for c in CLUES:
        names.append("%s_step_dma" % c)
    return names


METRICS = metric_names()


def question_features(seq):
    feats = {}
    for c in CLUES:
        xs = seq[c]
        n = len(xs)
        for k in LAGS:
            key = "%s_lag%d" % (c, k)
            if n >= k + 2:
                feats[key] = pearson(xs[k:], xs[:-k])
            else:
                feats[key] = None
        if n >= 2:
            diff = [xs[t] - xs[t - 1] for t in range(1, n)]
            feats["%s_step_dma" % c] = mean(abs(d) for d in diff)
        else:
            feats["%s_step_dma" % c] = None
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
    cross = {("%s_lag%d" % (c, k)): {"paired": 0, "equal": 0}
             for c in CLUES for k in LAGS}
    p1 = {x["qid"]: x for x in result["carriers"]["p761"]["per_q"]}
    p2 = {x["qid"]: x for x in result["carriers"]["p762"]["per_q"]}
    for qid in p1:
        if qid not in p2:
            continue
        for c in CLUES:
            for k in LAGS:
                key = "%s_lag%d" % (c, k)
                a, b = p1[qid].get(key), p2[qid].get(key)
                if finite_num(a) and finite_num(b):
                    cross[key]["paired"] += 1
                    if abs(a - b) <= EPS:
                        cross[key]["equal"] += 1
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p923_lagk_autocorr.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    for tag in result["carriers"]:
        L = result["carriers"][tag]
        print("\n==", tag, "== n_q:", L["n_q"])
        for c in CLUES:
            row = []
            for k in LAGS:
                g = L["group"]["%s_lag%d" % (c, k)]
                row.append("lag%d B=%s O=%s d=%s" % (
                    k,
                    None if g["median_B"] is None else round(g["median_B"], 3),
                    None if g["median_O"] is None else round(g["median_O"], 3),
                    None if g["cohens_d"] is None else round(g["cohens_d"], 3)))
            print(" ", c, " | ".join(row))
    print("\ncross equal:", {k: v["equal"] for k, v in cross.items()},
          "paired:", {k: v["paired"] for k, v in cross.items()})


if __name__ == "__main__":
    main()
