# p922 题内三线索相邻步方向翻转率静态普查（题级 + 相邻步两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性」。
#   883 做了秩趋势 flip/mono/oscillation；887 做了 lag-1 自相关；917 做了相邻步标量差分强度；
#   918 做了步间向量余弦；921 做了轨迹几何长度/曲折度。本轮补方向形态层：
#   把每题三线索 z 序列按相邻步切成方向（升 / 降 / 平），量单线索非平占比、方向交替（翻转）占比，
#   以及三轴联合同向占比，按 BAD/OK 分组，看弥散链是否来回摆、特异链是否沿一个方向走。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三槽都有限才纳入该点；题内 z-score（sd<=1e-12 记 0）。
#   相邻对 i（m=n-1 个）：delta[j]=z[i+1,j]-z[i,j]；sign[j]=+1 升 / -1 降 / 0 平（|delta|<=EPS）。
#   单线索：nonflat_rate=非平相邻对/m；flip_rate=相邻方向交替对/相邻非平对（分母 0 记 None）。
#   联合：aligned_rate=三轴全升或全降的相邻对/m；n_nonflat=相邻对三轴非平计数(0..3)。
#   题内 n>=2 才出量；题级 n<4 不出组统计。
#   题级：按 BAD/OK 报 n/mean/median/mean_diff/Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   相邻步层：每个相邻对归属该步所在题标签；按组报 n/mean n_nonflat/aligned 占比/median。
#   跨载体按 qid 配对题级 aligned_rate 数值相等数。
# 不扫阈值、不做显著性推断；非有限跳过；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import os
import statistics

import numpy as np

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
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


def zscore_rows(mat):
    arr = np.asarray(mat, dtype=float)
    mu = arr.mean(axis=0)
    sd = arr.std(axis=0, ddof=0)
    sd[sd <= EPS] = 0.0
    z = np.zeros_like(arr)
    for j in range(arr.shape[1]):
        if sd[j] > 0:
            z[:, j] = (arr[:, j] - mu[j]) / sd[j]
    return z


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


METRICS = []
for c in CLUES:
    METRICS.append(c + "_nonflat")
    METRICS.append(c + "_flip")
METRICS.append("aligned")


def signs_of(z):
    # 返回 m 个相邻对、三轴符号矩阵 m x 3
    m = len(z) - 1
    sig = np.zeros((m, len(CLUES)))
    for i in range(m):
        for j in range(len(CLUES)):
            d = z[i + 1, j] - z[i, j]
            if d > EPS:
                sig[i, j] = 1
            elif d < -EPS:
                sig[i, j] = -1
            else:
                sig[i, j] = 0
    return sig


def question_features(sig):
    m = len(sig)
    feats = {}
    pairs = []
    for j, c in enumerate(CLUES):
        col = sig[:, j]
        nonflat = [1 if s != 0 else 0 for s in col]
        feats[c + "_nonflat"] = statistics.mean(nonflat) if m else None
        flip_count = 0
        flip_denom = 0
        for k in range(1, m):
            if col[k] != 0 and col[k - 1] != 0:
                flip_denom += 1
                if col[k] == -col[k - 1]:
                    flip_count += 1
        feats[c + "_flip"] = (flip_count / flip_denom) if flip_denom > 0 else None
    aligned = 0
    for i in range(m):
        row = sig[i]
        if all(row == 1) or all(row == -1):
            aligned += 1
    feats["aligned"] = (aligned / m) if m else None
    for i in range(m):
        pairs.append({"n_nonflat": int(sum(1 for s in sig[i] if s != 0)),
                      "aligned": bool(all(sig[i] == 1) or all(sig[i] == -1))})
    return feats, pairs


def group_stats(by_metric):
    out = {}
    for m in METRICS:
        xb = [v for v in by_metric[m][1] if finite_num(v)]
        xo = [v for v in by_metric[m][0] if finite_num(v)]
        g = {"nB": len(xb), "nO": len(xo), "mean_B": None, "mean_O": None,
             "median_B": None, "median_O": None, "mean_diff": None, "cohens_d": None}
        if xb and xo:
            mb, mo = statistics.mean(xb), statistics.mean(xo)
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
        mat = []
        for v in vp:
            vals = [v.get(c) for c in CLUES]
            if all(finite_num(x) for x in vals):
                mat.append(vals)
        qrecs.append({"qid": r["qid"], "label": code, "mat": mat})
    out = {"n_q": len(qrecs), "per_q": [], "group": None, "step_layer": None}
    by_metric = {m: {1: [], 0: []} for m in METRICS}
    step_nn = {1: [], 0: []}
    step_aligned = {1: [], 0: []}
    for q in qrecs:
        if len(q["mat"]) < 2:
            blank = {m: None for m in METRICS}
            out["per_q"].append({"qid": q["qid"], "label": q["label"],
                                 "n": len(q["mat"]), **blank})
            continue
        z = zscore_rows(q["mat"])
        sig = signs_of(z)
        feats, pairs = question_features(sig)
        rec = {"qid": q["qid"], "label": q["label"], "n": len(q["mat"]), **feats}
        out["per_q"].append(rec)
        for m in METRICS:
            if finite_num(feats[m]):
                by_metric[m][q["label"]].append(feats[m])
        for p in pairs:
            step_nn[q["label"]].append(p["n_nonflat"])
            step_aligned[q["label"]].append(1 if p["aligned"] else 0)
    out["group"] = group_stats(by_metric)
    step_layer = {}
    for lab in (1, 0):
        nn = step_nn[lab]
        al = step_aligned[lab]
        step_layer[lab] = {
            "n": len(nn),
            "mean_n_nonflat": statistics.mean(nn) if nn else None,
            "median_n_nonflat": statistics.median(nn) if nn else None,
            "aligned_ratio": statistics.mean(al) if al else None,
        }
    out["step_layer"] = step_layer
    return out


def main():
    result = {"carriers": {}}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        result["carriers"][tag] = analyze(rows)
    cross = {"paired": 0, "equal": 0}
    p1 = {x["qid"]: x for x in result["carriers"]["p761"]["per_q"]}
    p2 = {x["qid"]: x for x in result["carriers"]["p762"]["per_q"]}
    for qid in p1:
        if qid in p2 and p1[qid].get("aligned") is not None and p2[qid].get("aligned") is not None:
            cross["paired"] += 1
            if abs(p1[qid]["aligned"] - p2[qid]["aligned"]) <= EPS:
                cross["equal"] += 1
    result["cross"] = cross
    out_path = os.path.join(REPORTS, "p922_direction_flip.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
    print("written", out_path)
    for tag in FILES:
        g = result["carriers"][tag]["group"]
        print(tag, "aligned", g["aligned"])
        print(tag, "step_layer", result["carriers"][tag]["step_layer"])
    print("cross", cross)


if __name__ == "__main__":
    main()
