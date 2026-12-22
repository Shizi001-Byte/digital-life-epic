# p910 题级三线索均值 vs 末值偏差 连续秩相关静态普查（20 题，静态，纯代码侧，无正则）
# 主线 B 命题：903/904 测的是二分类（对错标签）判别力；本轮换连续因变量——
#   末值偏差（abs=|mf-gf|，rel=abs/(|gf|+eps)）与三线索题级均值的 Pearson/Spearman 秩相关。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD/OK）、model_final 有限、gold_final 有限；UNJ/None 单列不并入。
# 线索：ent / top1_p / digit_lp_mean（vp 内有限值均值为题级水平）。
# 口径：Spearman 并列平均秩；非有限跳过；n<4 不出量记 None；不扫阈值、不做显著性推断。
# 边界：OK 组 rel 多为 0 大并列，连续秩相关受并列退化；n=19 小样本、同题相关，不外推泛化。
import json
import os
import statistics

ROOT = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
CLUES = ["ent", "top1_p", "digit_lp_mean"]
EPS = 1e-6


def load_jsonl(path):
    out = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out


def is_finite(x):
    if isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    return x == x and abs(x) != float("inf")


def code_label(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def fmean(vals):
    vals = [v for v in vals if is_finite(v)]
    if not vals:
        return None
    return statistics.mean(vals)


def rankdata(vals):
    # 并列平均秩（1 起）
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(x, y):
    n = len(x)
    if n < 2:
        return None
    mx = statistics.mean(x)
    my = statistics.mean(y)
    sx = statistics.stdev(x) if n >= 2 else 0.0
    sy = statistics.stdev(y) if n >= 2 else 0.0
    if sx == 0 or sy == 0:
        return None
    cov = sum((x[i] - mx) * (y[i] - my) for i in range(n)) / n
    return cov / (sx * sy)


def spearman(x, y):
    if len(x) < 2:
        return None
    rx = rankdata(x)
    ry = rankdata(y)
    return pearson(rx, ry)


def build_rows(docs):
    rows = []
    unjudge = []
    for d in docs:
        qid = d["qid"]
        lab = code_label(d.get("v4_label"))
        mf = d.get("model_final")
        gf = d.get("gold_final")
        if lab is None or not is_finite(mf) or not is_finite(gf):
            unjudge.append(qid)
            continue
        means = {}
        for c in CLUES:
            means[c] = fmean([vp.get(c) for vp in d.get("vp", [])])
        abs_dist = abs(mf - gf)
        rel = abs_dist / (abs(gf) + EPS)
        rows.append({
            "qid": qid,
            "label": d.get("v4_label"),
            "label_code": lab,
            "mf": mf,
            "gf": gf,
            "abs_dist": abs_dist,
            "rel": rel,
            "fmean": means,
        })
    return rows, unjudge


def group_rel_stats(rows):
    out = {}
    for tag, sub in [("BAD", [r for r in rows if r["label_code"] == 1]),
                     ("OK", [r for r in rows if r["label_code"] == 0])]:
        rels = [r["rel"] for r in sub]
        if not rels:
            out[tag] = {"n": 0}
            continue
        out[tag] = {
            "n": len(rels),
            "rel_zero": sum(1 for v in rels if v == 0.0),
            "rel_nonzero": sum(1 for v in rels if v != 0.0),
            "rel_mean": statistics.mean(rels),
            "rel_median": statistics.median(rels),
            "abs_mean": statistics.mean([r["abs_dist"] for r in sub]),
        }
    return out


def carrier(docs):
    rows, unjudge = build_rows(docs)
    result = {"n_judge": len(rows), "unjudge_qid": unjudge,
              "group_rel": group_rel_stats(rows), "per_clue": {}}
    for c in CLUES:
        pairs = [(r["fmean"][c], r["rel"], r["abs_dist"], r["qid"])
                 for r in rows if r["fmean"][c] is not None]
        x = [p[0] for p in pairs]
        if len(x) < 4:
            result["per_clue"][c] = {"n": len(x), "pearson_rel": None,
                                      "spearman_rel": None, "pearson_abs": None,
                                      "spearman_abs": None}
            continue
        yrel = [p[1] for p in pairs]
        yabs = [p[2] for p in pairs]
        result["per_clue"][c] = {
            "n": len(x),
            "pearson_rel": pearson(x, yrel),
            "spearman_rel": spearman(x, yrel),
            "pearson_abs": pearson(x, yabs),
            "spearman_abs": spearman(x, yabs),
            "pairs": [{"qid": p[3], "x": p[0], "rel": p[1], "abs": p[2]} for p in pairs],
        }
    return result


def main():
    p761 = load_jsonl(os.path.join(ROOT, "p761_value_points.jsonl"))
    p762 = load_jsonl(os.path.join(ROOT, "p762_value_points.jsonl"))
    report = {
        "caliber": "题级三线索均值 vs 末值偏差 连续相关；Spearman 并列平均秩；n<4 None；非有限跳过；不做显著性推断",
        "carriers": {"p761_v3": carrier(p761), "p762_v4": carrier(p762)},
    }
    out = os.path.join(ROOT, "p910_clue_vs_final_deviation.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print("written", out)
    for c in CLUES:
        for car in ["p761_v3", "p762_v4"]:
            pc = report["carriers"][car]["per_clue"][c]
            print(car, c, "n=", pc["n"], "sp_rel=", pc["spearman_rel"],
                  "pear_rel=", pc["pearson_rel"], "sp_abs=", pc["spearman_abs"])


if __name__ == "__main__":
    main()
