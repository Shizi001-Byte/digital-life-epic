# p911 对错两组在 vp 位置坐标上的采样窗覆盖与重叠静态普查（20 题，静态，纯代码侧，无正则）
# 主线 B 命题：接景华 2017 走廊信——「样本没碰到的东西，不能算它污染过」。
#   本轮先量 BAD/OK 两组在 vp 位置坐标（题内 r_line、r_tok、原始 line/tok）上各自铺开在哪、
#   区间有没有重叠；若两组坐标本就被采样窗隔开，位置类线索的分离可能是取景差而非文本/推理差。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD/OK）；UNJ/None 单列不并入。
# 口径：r_line=(line-lmin)/(lmax-lmin)，span=0 记 0.5；r_tok 同；题级层另报原始 mean line。
#   区间重叠宽度：max(minB,minO) <= min(maxB,maxO) 则 overlap=min(max)-max(min)，否则 0。
#   区间外点：某组点落在另一组坐标 [min,max] 之外的比例。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出量记 None。
import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}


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
    if isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    return x == x and abs(x) != float("inf")


def mean(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.mean(vals)


def median(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.median(vals)


def group_stats(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "min": min(vals),
        "max": max(vals),
        "mean": mean(vals),
        "median": median(vals),
    }


def overlap_width(a, b):
    # a,b 为组统计 dict（min/max）
    if not a.get("n") or not b.get("n"):
        return None
    lo = max(a["min"], b["min"])
    hi = min(a["max"], b["max"])
    return max(0.0, hi - lo)


def outside_ratio(points, other):
    # points 数值列表；other 组统计 dict；落区间外比例
    if not other.get("n"):
        return None
    inside = [p for p in points if finite_num(p) and other["min"] - 1e-12 <= p <= other["max"] + 1e-12]
    points = [p for p in points if finite_num(p)]
    if not points:
        return None
    return 1.0 - len(inside) / len(points)


def probe(rows):
    # 每题题内归一化坐标；返回单点记录与题级记录
    point_recs = []
    qlevel = {}
    for r in rows:
        lab = code_label(r.get("v4_label"))
        vp = r.get("vp") or []
        if not vp:
            continue
        lines = [v.get("line") for v in vp if finite_num(v.get("line"))]
        toks = [v.get("tok") for v in vp if finite_num(v.get("tok"))]
        lmin, lmax = (min(lines), max(lines)) if lines else (None, None)
        tmin, tmax = (min(toks), max(toks)) if toks else (None, None)
        lspan = (lmax - lmin) if lmin is not None else 0
        tspan = (tmax - tmin) if tmin is not None else 0
        qr_line, qr_tok, qline, qtok = [], [], [], []
        for v in vp:
            line = v.get("line")
            tok = v.get("tok")
            rl = 0.5 if lspan == 0 else (line - lmin) / lspan
            rt = 0.5 if tspan == 0 else (tok - tmin) / tspan
            rec = {"qid": r["qid"], "label": lab}
            if finite_num(line):
                rec["line"] = line
                rec["r_line"] = rl
                qr_line.append(rl)
                qline.append(line)
            if finite_num(tok):
                rec["tok"] = tok
                rec["r_tok"] = rt
                qr_tok.append(rt)
                qtok.append(tok)
            if lab is not None:
                point_recs.append(rec)
        if lab is not None:
            qlevel[r["qid"]] = {
                "label": lab,
                "mean_r_line": mean(qr_line),
                "mean_r_tok": mean(qr_tok),
                "mean_line": mean(qline),
                "mean_tok": mean(qtok),
                "n_vp": len(vp),
            }
    return point_recs, qlevel


def layer_summary(recs, coord):
    bad = [r[coord] for r in recs if r["label"] == 1 and finite_num(r.get(coord))]
    ok = [r[coord] for r in recs if r["label"] == 0 and finite_num(r.get(coord))]
    sb, so = group_stats(bad), group_stats(ok)
    ow = overlap_width(sb, so)
    return {
        "coord": coord,
        "BAD": sb,
        "OK": so,
        "overlap_width": ow,
        "BAD_outside_OK": outside_ratio(bad, so),
        "OK_outside_BAD": outside_ratio(ok, sb),
    }


def main():
    out = {"carriers": {}, "cross_carrier": {}}
    qlevel_by = {}
    for tag, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        point_recs, qlevel = probe(rows)
        qlevel_by[tag] = qlevel
        point_layers = [layer_summary(point_recs, c) for c in ("r_line", "r_tok", "line", "tok")]
        # 题级层
        qbad = [q for q in qlevel.values() if q["label"] == 1]
        qok = [q for q in qlevel.values() if q["label"] == 0]
        q_layers = {}
        for c in ("mean_r_line", "mean_r_tok", "mean_line", "mean_tok"):
            b = [q[c] for q in qbad if finite_num(q.get(c))]
            o = [q[c] for q in qok if finite_num(q.get(c))]
            sb, so = group_stats(b), group_stats(o)
            q_layers[c] = {
                "BAD": sb,
                "OK": so,
                "overlap_width": overlap_width(sb, so),
                "BAD_outside_OK": outside_ratio(b, so),
                "OK_outside_BAD": outside_ratio(o, sb),
            }
        out["carriers"][tag] = {
            "n_questions": len(rows),
            "n_labeled_q": len(qlevel),
            "point_layer": point_layers,
            "qlevel_layer": q_layers,
        }

    # 跨载体：同 qid 题级位置均值差
    a, b = qlevel_by["p761"], qlevel_by["p762"]
    diff = {}
    for q in sorted(set(a) & set(b)):
        if a[q]["label"] != b[q]["label"]:
            continue
        diff[q] = {
            "label": a[q]["label"],
            "d_mean_r_line": a[q]["mean_r_line"] - b[q]["mean_r_line"],
            "d_mean_r_tok": a[q]["mean_r_tok"] - b[q]["mean_r_tok"],
            "d_mean_line": a[q]["mean_line"] - b[q]["mean_line"],
        }
    out["cross_carrier"]["same_label_q"] = len(diff)
    out["cross_carrier"]["diff_q"] = sorted(set(a) & set(b) - set(diff))
    out["cross_carrier"]["by_q"] = diff

    dst = os.path.join(REPORTS, "p911_position_window_coverage.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for tag in FILES:
        print(tag, "labeled_q", out["carriers"][tag]["n_labeled_q"])
        for layer in out["carriers"][tag]["point_layer"]:
            print("  point", layer["coord"], "ow=", round(layer["overlap_width"], 4) if layer["overlap_width"] is not None else None,
                  "B_out=", round(layer["BAD_outside_OK"], 3) if layer["BAD_outside_OK"] is not None else None,
                  "O_out=", round(layer["OK_outside_BAD"], 3) if layer["OK_outside_BAD"] is not None else None)
        for c, layer in out["carriers"][tag]["qlevel_layer"].items():
            print("  q", c, "ow=", round(layer["overlap_width"], 4) if layer["overlap_width"] is not None else None,
                  "B_out=", round(layer["BAD_outside_OK"], 3) if layer["BAD_outside_OK"] is not None else None,
                  "O_out=", round(layer["OK_outside_BAD"], 3) if layer["OK_outside_BAD"] is not None else None)


if __name__ == "__main__":
    main()
