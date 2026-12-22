# p914 三线索题级向量联合分类静态普查（1-NN 留一 + 质心距离分类，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制③后半「6 位硬二值化后共线性导致有效维度不足 2」。
#   前面 874/886/905 已从相关与互信息侧证共线，903/904/907 从单线索判别侧证弱。
#   本轮换到判别端：把每题三线索题级均值向量当成一个样本，看多线索合起来能否分对错——
#   1-NN 留一（排除自己）与质心距离分类，对照多数类基线；另报单线索 1-NN 对照多线索增益。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一线索题级均值缺失则该题跳过。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   题级 fmean[c] = vp 内有限值均值；向量 x_q。
#   全样本 z-score 三轴（mean/sd 全样本，sd=0 记 0）。
#   1-NN LOO：留一，在其余样本找欧氏最近邻，按最近邻标签判；报准确率/错误率/FN/FP。
#   质心分类：同批样本上算 BAD/OK 质心，判到更近质心；同批非留出，注明。
#   单线索 1-NN：三轴各跑一遍 1-NN LOO，对照多线索是否带来增益。
#   跨载体按 qid 配对：标签一致、两载体分类是否一致。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出量记 None。
import json
import os
import math
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]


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


def clue_mean(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.mean(vals)


def zscore_rows(rows_vec):
    # rows_vec: list[list[float]]；返回 z 化矩阵
    n = len(rows_vec)
    d = len(CLUES)
    means = []
    sds = []
    for j in range(d):
        col = [r[j] for r in rows_vec]
        means.append(statistics.mean(col))
        sds.append(statistics.stdev(col) if n >= 2 else 0.0)
    out = []
    for r in rows_vec:
        z = []
        for j in range(d):
            sd = sds[j]
            z.append(0.0 if sd == 0 else (r[j] - means[j]) / sd)
        out.append(z)
    return out


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def nn_loo(zmat, labels):
    n = len(zmat)
    preds = []
    details = []
    for i in range(n):
        best_j = None
        best_d = None
        for j in range(n):
            if j == i:
                continue
            dd = dist(zmat[i], zmat[j])
            if best_d is None or dd < best_d:
                best_d = dd
                best_j = j
        pred = labels[best_j]
        preds.append(pred)
        details.append({"i": i, "nn_j": best_j, "nn_dist": best_d, "pred": pred, "true": labels[i]})
    return summarize(labels, preds), details


def centroid_class(zmat, labels):
    # 同批质心（非留出）
    bad = [zmat[i] for i in range(len(zmat)) if labels[i] == 1]
    ok = [zmat[i] for i in range(len(zmat)) if labels[i] == 0]
    d = len(CLUES)

    def centroid(group):
        if not group:
            return None
        return [statistics.mean([g[j] for g in group]) for j in range(d)]

    cb = centroid(bad)
    co = centroid(ok)
    preds = []
    details = []
    for i in range(len(zmat)):
        if cb is None:
            pred = 0
        elif co is None:
            pred = 1
        else:
            pred = 1 if dist(zmat[i], cb) < dist(zmat[i], co) else 0
        preds.append(pred)
        details.append({"i": i, "pred": pred, "true": labels[i]})
    return summarize(labels, preds), details


def summarize(labels, preds):
    n = len(labels)
    tp = fn = fp = tn = 0
    for t, p in zip(labels, preds):
        if t == 1 and p == 1:
            tp += 1
        elif t == 1 and p == 0:
            fn += 1
        elif t == 0 and p == 1:
            fp += 1
        else:
            tn += 1
    correct = tp + tn
    return {
        "n": n, "nB": sum(1 for t in labels if t == 1), "nO": sum(1 for t in labels if t == 0),
        "TP": tp, "FN": fn, "FP": fp, "TN": tn,
        "accuracy": None if n == 0 else correct / n,
        "error_rate": None if n == 0 else 1 - correct / n,
    }


def per_clue_nn(zmat, labels, clue_idx):
    n = len(zmat)
    preds = []
    for i in range(n):
        best_j = None
        best_d = None
        for j in range(n):
            if j == i:
                continue
            dd = abs(zmat[i][clue_idx] - zmat[j][clue_idx])
            if best_d is None or dd < best_d:
                best_d = dd
                best_j = j
        preds.append(labels[best_j])
    return summarize(labels, preds)


def per_carrier(rows):
    qid_list = []
    vec = []
    labels = []
    qlabel = {}
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        qlabel[qid] = r.get("v4_label")
        vps = r.get("vp") or []
        fmean = {}
        skip = False
        for c in CLUES:
            mv = clue_mean([vp.get(c) for vp in vps])
            if mv is None:
                skip = True
                break
            fmean[c] = mv
        if skip:
            continue
        qid_list.append(qid)
        vec.append([fmean[c] for c in CLUES])
        labels.append(code)

    n = len(labels)
    result = {"n_q": n, "qids": qid_list, "qlabel": qlabel}
    if n < 4:
        result["note"] = "n<4 不出量"
        return result

    zmat = zscore_rows(vec)
    # 多数类基线
    nB = sum(1 for t in labels if t == 1)
    nO = n - nB
    baseline = {"majority_class": "OK" if nO >= nB else "BAD",
                "majority_accuracy": max(nB, nO) / n}

    nn_sum, nn_det = nn_loo(zmat, labels)
    result["baseline"] = baseline
    result["nn_loo"] = {"summary": nn_sum, "detail": nn_det}

    cent_sum, cent_det = centroid_class(zmat, labels)
    result["centroid"] = {"summary": cent_sum, "detail": cent_det, "note": "同批样本上算质心，非留出集"}

    result["per_clue_nn_loo"] = {}
    for j, c in enumerate(CLUES):
        result["per_clue_nn_loo"][c] = per_clue_nn(zmat, labels, j)

    return result


def cross_carrier(a, b):
    pairs = []
    match = 0
    for q in sorted(set(a["qlabel"]) & set(b["qlabel"])):
        la, lb = a["qlabel"].get(q), b["qlabel"].get(q)
        lm = la == lb
        match += 1 if lm else 0
        pairs.append({"qid": q, "label_a": la, "label_b": lb, "label_match": lm})
    return {"n_paired": len(pairs), "n_label_match": match, "pairs": pairs}


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES,
                    "note": "v4_label 可判纳入；UNJ/None 单列；纯代码侧无正则；不做显著性推断；质心分类为同批非留出"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        loaded[key] = rows
        out["carriers"][key] = per_carrier(rows)
    out["cross"] = cross_carrier(out["carriers"]["p761"], out["carriers"]["p762"])
    dst = os.path.join(REPORTS, "p914_joint_classification.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        c = out["carriers"][key]
        if "nn_loo" not in c:
            print(key, c)
            continue
        print(key, "n_q", c["n_q"], "baseline", round(c["baseline"]["majority_accuracy"], 4))
        print("  nn_loo", c["nn_loo"]["summary"])
        print("  centroid", c["centroid"]["summary"])
        for cl in CLUES:
            print("  clue", cl, c["per_clue_nn_loo"][cl])
    print("cross paired", out["cross"]["n_paired"], "label_match", out["cross"]["n_label_match"])


if __name__ == "__main__":
    main()
