# p912 三线索退化/缺失点按对错标签分组富集静态普查（20 题，静态，纯代码侧，无正则）
# 主线 B 命题：900 做了字段健康度全样本普查，本轮把「退化点」按对错标签拆开，
#   看 BAD 题与 OK 题在 vp 线索上是否各自富集缺失/非有限/布尔槽位，以及 top1_is_digit 形态占比。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD/OK）；UNJ/None 单列不并入。
# 线索槽位：ent / top1_p / digit_lp_mean；另记 top1_is_digit（bool）。
# 分类：missing(None) / bool / nan(x!=x) / inf(abs==inf) / finite。
#   退化槽位 = missing ∪ bool ∪ nan ∪ inf（即非 finite_num）。
# 两层：单点层（混合所有 vp 槽位）、题级层（每题退化占比=退化槽位/(n_vp*3)，按组取 mean/median/std）。
# 跨载体按 qid 配对：标签一致与否、退化占比差。
# 不扫阈值、不做显著性推断；非有限单列；n<4 不出量记 None。
import json
import os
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


def classify(x):
    if x is None:
        return "missing"
    if isinstance(x, bool):
        return "bool"
    if not isinstance(x, (int, float)):
        return "other"
    if x != x:
        return "nan"
    if abs(x) == float("inf"):
        return "inf"
    return "finite"


def finite_num(x):
    return classify(x) == "finite"


def mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not vals:
        return None
    return statistics.mean(vals)


def median(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not vals:
        return None
    return statistics.median(vals)


def stdev(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if len(vals) < 2:
        return None
    return statistics.stdev(vals)


def per_carrier(rows):
    zero_clue = {c: {"missing": 0, "bool": 0, "nan": 0, "inf": 0, "finite": 0} for c in CLUES}
    point = {"BAD": {"slots": 0, "degraded": 0, "by_clue": json.loads(json.dumps(zero_clue)), "isdigit_true": 0, "isdigit_slots": 0},
             "OK": {"slots": 0, "degraded": 0, "by_clue": json.loads(json.dumps(zero_clue)), "isdigit_true": 0, "isdigit_slots": 0}}
    qlevel = {"BAD": [], "OK": []}
    qdetail = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        grp = "BAD" if code == 1 else "OK"
        vps = r.get("vp") or []
        n_vp = len(vps)
        deg_slots = 0
        clue_slot = {c: {"missing": 0, "bool": 0, "nan": 0, "inf": 0, "finite": 0} for c in CLUES}
        isdigit_true = 0
        for vp in vps:
            for c in CLUES:
                cls = classify(vp.get(c))
                clue_slot[c][cls] += 1
                point[grp]["by_clue"][c][cls] += 1
                point[grp]["slots"] += 1
                if cls != "finite":
                    deg_slots += 1
                    point[grp]["degraded"] += 1
            d = vp.get("top1_is_digit")
            if isinstance(d, bool):
                point[grp]["isdigit_slots"] += 1
                if d:
                    point[grp]["isdigit_true"] += 1
        ratio = deg_slots / (n_vp * len(CLUES)) if n_vp > 0 else None
        qlevel[grp].append(ratio)
        qdetail.append({
            "qid": r.get("qid"), "label": r.get("v4_label"), "n_vp": n_vp,
            "degraded_slots": deg_slots, "degraded_ratio": ratio,
            "isdigit_true": isdigit_true,
        })
    # 汇总题级
    qlevel_summary = {}
    for grp in ["BAD", "OK"]:
        vals = [v for v in qlevel[grp] if v is not None]
        qlevel_summary[grp] = {
            "n_q": len(vals), "mean_deg_ratio": mean(vals),
            "median_deg_ratio": median(vals), "std_deg_ratio": stdev(vals),
        }
    # 单点层汇总占比
    point_summary = {}
    for grp in ["BAD", "OK"]:
        g = point[grp]
        point_summary[grp] = {
            "n_slots": g["slots"], "n_degraded": g["degraded"],
            "deg_ratio": (g["degraded"] / g["slots"]) if g["slots"] else None,
            "isdigit_true": g["isdigit_true"], "isdigit_slots": g["isdigit_slots"],
            "isdigit_ratio": (g["isdigit_true"] / g["isdigit_slots"]) if g["isdigit_slots"] else None,
            "by_clue": g["by_clue"],
        }
    return {"pointlevel": point_summary, "qlevel": qlevel_summary, "qdetail": qdetail}


def cross_carrier(a, b):
    da = {x["qid"]: x for x in a["qdetail"]}
    db = {x["qid"]: x for x in b["qdetail"]}
    pairs = []
    match = 0
    same = 0
    for q in sorted(set(da) & set(db)):
        la, lb = da[q]["label"], db[q]["label"]
        lm = la == lb
        match += 1 if lm else 0
        ra = da[q]["degraded_ratio"]
        rb = db[q]["degraded_ratio"]
        if ra is not None and rb is not None:
            same += 1
        pairs.append({"qid": q, "label_a": la, "label_b": lb, "label_match": lm,
                      "deg_ratio_a": ra, "deg_ratio_b": rb,
                      "deg_ratio_diff": (ra - rb) if (ra is not None and rb is not None) else None})
    return {"n_paired": match, "n_label_match": match, "n_ratio_compared": same, "pairs": pairs}


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES, "note": "v4_label 可判纳入；UNJ/None 单列；纯代码侧无正则"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        loaded[key] = rows
        out["carriers"][key] = per_carrier(rows)
    out["cross"] = cross_carrier(out["carriers"]["p761"], out["carriers"]["p762"])
    dst = os.path.join(REPORTS, "p912_clue_degradation_by_label.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        pl = out["carriers"][key]["pointlevel"]
        ql = out["carriers"][key]["qlevel"]
        print(key, "point BAD deg", pl["BAD"]["deg_ratio"], "OK deg", pl["OK"]["deg_ratio"],
              "isdigit B", pl["BAD"]["isdigit_ratio"], "O", pl["OK"]["isdigit_ratio"])
        print("   qlevel BAD", ql["BAD"]["mean_deg_ratio"], "OK", ql["OK"]["mean_deg_ratio"])
    print("cross paired", out["cross"]["n_paired"], "label_match", out["cross"]["n_label_match"])


if __name__ == "__main__":
    main()
