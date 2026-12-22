# p918 题内步间三维线索向量余弦相似度 x 标签分组静态普查（题级 + 题间两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性信号」。
#   917 做了标量相邻步跳变强度，913 做了标量题间/题内方差分解；本轮换向量级口径——
#   把每题三线索(ent/top1_p/dlp)拼成三维向量，z-score 后看：题内相邻步向量是否近乎重合
#   （余弦接近 1、欧氏距离接近 0），题间向量方向是否一致。若题内步间向量近乎重合，说明
#   logits 向量在步间弥散、没有稳定的步骤级特异方向；若题间也近乎重合，说明题间同样无区分。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；三线索全样本 z-score（mean/sd 全纳入样本，sd=0 记 0）。
#   向量 v[i]=(ent_z, tp_z, dlp_z)；余弦 dot/(|a||b|)，任一范数<=1e-12 记 None。
#   题内：adj_cos=相邻步余弦；mean_adj_cos=其均值；mean_pair_cos=所有 i<j 步对余弦均值；
#   mean_euc=相邻步欧氏距离均值；qvec=题内向量逐维均值（题间层用）。
#   题级特征按 BAD/OK 分组报 n/mean_B/mean_O/mean_diff/Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   题间层：题级 qvec 两两余弦，分 BAD-BAD / OK-OK / BAD-OK 报 n/mean/median。
#   跨载体按 qid 配对题内 mean_adj_cos。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出组统计记 None；同题多点不独立计数虚高；BAD 题少，d 不外推。
import json
import os
import statistics
import math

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
                "median_B": None, "median_O": None, "mean_diff": None, "cohens_d": None}
    mb, mo = statistics.mean(xb), statistics.mean(xo)
    ps = pooled_sd(xb, xo)
    d = None if ps is None else (mb - mo) / ps
    return {"nB": len(xb), "nO": len(xo), "mean_B": mb, "mean_O": mo,
            "median_B": statistics.median(xb), "median_O": statistics.median(xo),
            "mean_diff": mb - mo, "cohens_d": d}


def zscore_all(points_by_clue):
    # points_by_clue: clue -> list of finite raw values；返回 clue -> (mean, sd)
    z = {}
    for c in CLUES:
        vals = points_by_clue[c]
        mu = statistics.mean(vals) if vals else 0.0
        sd = statistics.stdev(vals) if len(vals) >= 2 else 0.0
        z[c] = (mu, sd)
    return z


def to_z(x, c, z):
    mu, sd = z[c]
    if sd <= EPS:
        return 0.0
    return (x - mu) / sd


def cosine(a, b):
    na = math.sqrt(sum(v * v for v in a))
    nb = math.sqrt(sum(v * v for v in b))
    if na <= EPS or nb <= EPS:
        return None
    dot = sum(a[i] * b[i] for i in range(len(a)))
    return dot / (na * nb)


def euc(a, b):
    return math.sqrt(sum((a[i] - b[i]) ** 2 for i in range(len(a))))


def build_qrecs(rows, z):
    qrecs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        vps = [vp for vp in (r.get("vp") or [])
               if all(finite_num(vp.get(c)) for c in CLUES)]
        vps.sort(key=lambda vp: (vp.get("line"), vp.get("tok")))
        vecs = []
        for vp in vps:
            vecs.append([to_z(vp.get(c), c, z) for c in CLUES])
        qrec = {"qid": qid, "label": code, "vecs": vecs, "feat": None, "qvec": None}
        if len(vecs) >= 2:
            adj_cos = []
            adj_euc = []
            for i in range(1, len(vecs)):
                cc = cosine(vecs[i], vecs[i - 1])
                if cc is not None:
                    adj_cos.append(cc)
                adj_euc.append(euc(vecs[i], vecs[i - 1]))
            pair_cos = []
            for i in range(len(vecs)):
                for j in range(i + 1, len(vecs)):
                    cc = cosine(vecs[i], vecs[j])
                    if cc is not None:
                        pair_cos.append(cc)
            qvec = [statistics.mean(v[k] for v in vecs) for k in range(len(CLUES))]
            qrec["feat"] = {
                "mean_adj_cos": statistics.mean(adj_cos) if adj_cos else None,
                "mean_pair_cos": statistics.mean(pair_cos) if pair_cos else None,
                "mean_euc": statistics.mean(adj_euc) if adj_euc else None,
                "n_vec": len(vecs),
            }
            qrec["qvec"] = qvec
        qrecs.append(qrec)
    return qrecs


QFEATS = ["mean_adj_cos", "mean_pair_cos", "mean_euc"]


def qlevel_group(qrecs):
    out = {}
    for f in QFEATS:
        by = {1: [], 0: []}
        for q in qrecs:
            if q["feat"] is not None and finite_num(q["feat"][f]):
                by[q["label"]].append(q["feat"][f])
        out[f] = group_stats(by)
    return out


def inter_qgroup(qrecs):
    qvecs = [(q["label"], q["qvec"]) for q in qrecs if q["qvec"] is not None]
    buckets = {"BB": [], "OO": [], "BO": []}
    for i in range(len(qvecs)):
        li, vi = qvecs[i]
        for j in range(i + 1, len(qvecs)):
            lj, vj = qvecs[j]
            cc = cosine(vi, vj)
            if cc is None:
                continue
            if li == 1 and lj == 1:
                buckets["BB"].append(cc)
            elif li == 0 and lj == 0:
                buckets["OO"].append(cc)
            else:
                buckets["BO"].append(cc)
    out = {}
    for k, vals in buckets.items():
        out[k] = {"n": len(vals),
                  "mean": statistics.mean(vals) if vals else None,
                  "median": statistics.median(vals) if vals else None}
    return out


def cross_carrier(a, b):
    qa = {q["qid"]: q["feat"] for q in a}
    qb = {q["qid"]: q["feat"] for q in b}
    pairs = sorted(set(qa) & set(qb))
    rows = []
    for q in pairs:
        fa, fb = qa[q], qb[q]
        if fa is None or fb is None:
            continue
        ca, cb = fa["mean_adj_cos"], fb["mean_adj_cos"]
        if finite_num(ca) and finite_num(cb):
            rows.append({"qid": q, "same": ca == cb, "cos_a": ca, "cos_b": cb})
    return {"n_paired": len(pairs), "n_compared": len(rows),
            "same": sum(1 for x in rows if x["same"]), "rows": rows}


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES, "features": QFEATS,
                    "note": "v4_label 可判纳入；UNJ/None 单列；三线索全样本 z-score；纯代码侧无正则；"
                            "不做显著性推断；同题多点不独立计数虚高；BAD 题少，d 不外推泛化；"
                            "n_vp 小(0-7)余弦噪声大，仅作静态形状普查"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        # 全样本线索原始值（纳入可判题）
        raw = {c: [] for c in CLUES}
        for r in rows:
            if code_label(r.get("v4_label")) is None:
                continue
            for vp in (r.get("vp") or []):
                for c in CLUES:
                    if finite_num(vp.get(c)):
                        raw[c].append(vp.get(c))
        z = zscore_all(raw)
        qrecs = build_qrecs(rows, z)
        loaded[key] = qrecs
        out["carriers"][key] = {"n_q": len(qrecs),
                                "n_q_with_vec": sum(1 for q in qrecs if q["feat"] is not None),
                                "qlevel": qlevel_group(qrecs),
                                "inter": inter_qgroup(qrecs)}
    out["cross"] = cross_carrier(loaded["p761"], loaded["p762"])
    dst = os.path.join(REPORTS, "p918_vector_step_cosine.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        c = out["carriers"][key]
        print(key, "n_q", c["n_q"], "n_vec", c["n_q_with_vec"])
        for f in QFEATS:
            g = c["qlevel"][f]
            print("  q", f, "nB", g["nB"], "nO", g["nO"],
                  "diff", round(g["mean_diff"], 4) if g["mean_diff"] is not None else None,
                  "d", round(g["cohens_d"], 3) if g["cohens_d"] is not None else None)
        print("  inter", {k: (round(v["mean"], 4) if v["mean"] is not None else None, v["n"])
                          for k, v in c["inter"].items()})
    print("cross paired", out["cross"]["n_paired"], "compared", out["cross"]["n_compared"],
          "same", out["cross"]["same"])


if __name__ == "__main__":
    main()
