# p885: 题内单点留一(point-LOO)稳健性静态普查
# 875/876 的题级结论建立在题内 vp 全点均值 fmean 上。本轮逐点留一，
# 看 fmean 是否被某一两个 vp 杠杆点主导；与 879(剔题 LOO) 互补。
# 纯代码侧统计，无正则；不加载模型，不花 API。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = "/home/user/Doubao/chats/38439031943973378/p885/p885_point_loo.json"

CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"ent": "ent", "top1_p": "top1_p", "dlp": "digit_lp_mean"}


def load(fn):
    rows = {}
    for line in open(os.path.join(REPORTS, fn), encoding="utf-8"):
        line = line.strip()
        if not line:
            continue
        r = json.loads(line)
        rows[r["qid"]] = r
    return rows


def finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def rank(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    r = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r


def spearman(x, y):
    n = len(x)
    if n < 3:
        return None
    rx, ry = rank(x), rank(y)
    mx, my = statistics.mean(rx), statistics.mean(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    dx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    dy = math.sqrt(sum((b - my) ** 2 for b in ry))
    if dx == 0 or dy == 0:
        return None
    return num / (dx * dy)


def analyze_carrier(rows):
    out = {"questions": {}, "global": {}, "label_corr": {}}
    per_clue = {c: {"n_q": 0, "shift_ratio": [], "max_shift_ratio": [],
                    "sign_flip": 0, "dom_line_pos": []} for c in CLUES}
    label_records = {c: {"own": {"x": [], "y": []}, "v4": {"x": [], "y": []}} for c in CLUES}

    for qid in sorted(rows):
        r = rows[qid]
        vp = r["vp"]
        rec = {"label": r.get("label"), "v4_label": r.get("v4_label"),
               "n_vp": len(vp), "clues": {}}
        for c in CLUES:
            vals = [p[FIELD[c]] for p in vp if finite(p[FIELD[c]])]
            lines = [p["line"] for p in vp if finite(p[FIELD[c]])]
            if len(vals) < 2:
                rec["clues"][c] = {"n": len(vals), "excluded": "n<2"}
                continue
            fmean = statistics.mean(vals)
            shifts = []
            ratios = []
            loos = []
            contribs = []
            for i in range(len(vals)):
                rest = vals[:i] + vals[i + 1:]
                loo = statistics.mean(rest)
                shift = loo - fmean
                contrib = vals[i] - fmean
                loos.append(loo)
                shifts.append(shift)
                contribs.append(contrib)
                ratios.append(abs(shift) / max(abs(fmean), 1e-9))
            dom = max(range(len(vals)), key=lambda i: abs(contribs[i]))
            sign_flip = any(
                (fmean != 0 and loo != 0 and fmean * loo < 0)
                for loo in loos
            )
            lmin, lmax = min(lines), max(lines)
            dom_pos = 0.5 if lmax == lmin else (lines[dom] - lmin) / (lmax - lmin)
            rec["clues"][c] = {
                "n": len(vals),
                "fmean": round(fmean, 6),
                "max_abs_shift": round(max(abs(s) for s in shifts), 6),
                "median_shift_ratio": round(statistics.median(ratios), 6),
                "max_shift_ratio": round(max(ratios), 6),
                "dominant_idx": dom,
                "dominant_line": lines[dom],
                "dominant_contrib": round(contribs[dom], 6),
                "dominant_line_pos": round(dom_pos, 4),
                "sign_flip": sign_flip,
            }
            g = per_clue[c]
            g["n_q"] += 1
            g["shift_ratio"].append(statistics.median(ratios))
            g["max_shift_ratio"].append(max(ratios))
            if sign_flip:
                g["sign_flip"] += 1
            g["dom_line_pos"].append(dom_pos)

            for tag, lab in (("own", r.get("label")), ("v4", r.get("v4_label"))):
                if lab in ("BAD", "OK"):
                    label_records[c][tag]["x"].append(max(ratios))
                    label_records[c][tag]["y"].append(1 if lab == "BAD" else 0)

        out["questions"][str(qid)] = rec

    for c in CLUES:
        g = per_clue[c]
        sr = g["shift_ratio"]
        out["global"][c] = {
            "n_q": g["n_q"],
            "median_shift_ratio": round(statistics.median(sr), 6) if sr else None,
            "mean_shift_ratio": round(statistics.mean(sr), 6) if sr else None,
            "max_shift_ratio": round(max(g["max_shift_ratio"]), 6) if g["max_shift_ratio"] else None,
            "sign_flip_q": g["sign_flip"],
            "dom_pos_median": round(statistics.median(g["dom_line_pos"]), 4) if g["dom_line_pos"] else None,
        }
        for tag in ("own", "v4"):
            lr = label_records[c][tag]
            out["label_corr"][c + "_" + tag] = {
                "spearman_maxshift_vs_label": spearman(lr["x"], lr["y"]),
                "n": len(lr["x"]),
            }
    return out


def main():
    p761 = load("p761_value_points.jsonl")
    p762 = load("p762_value_points.jsonl")
    result = {"p761": analyze_carrier(p761), "p762": analyze_carrier(p762)}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print("written", OUT)
    for car in ("p761", "p762"):
        print("==", car)
        for c in CLUES:
            g = result[car]["global"][c]
            print(" ", c, g)
        for c in CLUES:
            for tag in ("own", "v4"):
                k = c + "_" + tag
                print("   corr", k, result[car]["label_corr"][k])


if __name__ == "__main__":
    main()
