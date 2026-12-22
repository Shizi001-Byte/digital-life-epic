#!/usr/bin/env python3
# p908_label_group_dispersion.py
# 908 轮：标签组内部异质性（组内离散）静态普查（纯代码侧，无 re 调用）。
# 背景：901 看两组中心差、902 看效应量、903/904 看 AUROC、906 看离散 MI、907 看 LOO
#       稳定性；本轮补「组内宽度」层——错题组与对题组各自内部多散。若 BAD 组内部比
#       OK 组更异质，错题不是一个能被线索刻出的共同类；若两组内部都宽、组间中心差
#       又小，与判决③「有效维度不足 2」在离散层互证。
# 口径：
#   两层：qlevel（每题 vp 内有限值均值，每题一值）；pointlevel（混合单点，vp 内有限值）。
#   标签：v4_label，BAD 进错组、OK 进对组；UNJ/None/缺 不并入。
#   每组报：n、mean、median、std（样本标准差，n>=2）、iqr（线性插值）、range、min、max。
#   离散比 sd_ratio = std_B / std_O（任一为 0 或样本不足记 None）；
#   CV = std / |mean|（mean 近 0 记 None，仅作参考，主看 std）。
# 边界：同题多点不独立；题级 BAD 仅 4 道；n=20；本层只判组内散布，不做显著性推断、
#       不扫阈值；历史数据不重跑；raw logits 未落盘。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F761 = os.path.join(REPORTS, "p761_value_points.jsonl")
F762 = os.path.join(REPORTS, "p762_value_points.jsonl")
OUT = os.path.join(REPORTS, "p908_label_group_dispersion.json")
CLUES = ["ent", "top1_p", "digit_lp_mean"]


def load(path):
    rows = []
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) \
        and not math.isnan(x) and not math.isinf(x)


def label_bin(v):
    if v == "BAD":
        return 1
    if v == "OK":
        return 0
    return None


def percentile(sv, q):
    """线性插值分位，sv 为已排序升序列表。"""
    n = len(sv)
    if n == 1:
        return sv[0]
    pos = (n - 1) * q
    lo = math.floor(pos)
    hi = math.ceil(pos)
    if lo == hi:
        return sv[lo]
    return sv[lo] + (sv[hi] - sv[lo]) * (pos - lo)


def stats(vals):
    vals = [v for v in vals if finite(v)]
    n = len(vals)
    if n == 0:
        return None
    sv = sorted(vals)
    mean = statistics.mean(vals)
    out = {"n": n, "mean": mean, "median": statistics.median(vals),
           "min": sv[0], "max": sv[-1], "range": sv[-1] - sv[0]}
    if n >= 2:
        out["std"] = statistics.stdev(vals)
        out["iqr"] = percentile(sv, 0.75) - percentile(sv, 0.25)
        denom = abs(mean)
        out["cv"] = out["std"] / denom if denom > 1e-9 else None
    else:
        out["std"] = None
        out["iqr"] = None
        out["cv"] = None
    return out


def collect(rows, level):
    out = {c: {"BAD": [], "OK": []} for c in CLUES}
    for r in rows:
        y = label_bin(r.get("v4_label"))
        if y is None:
            continue
        grp = "BAD" if y == 1 else "OK"
        vp = r.get("vp", [])
        for c in CLUES:
            if level == "qlevel":
                vals = [v[c] for v in vp if finite(v.get(c))]
                if vals:
                    out[c][grp].append((r["qid"], statistics.mean(vals)))
            else:
                for v in vp:
                    x = v.get(c)
                    if finite(x):
                        out[c][grp].append((r["qid"], x))
    return out


def build(rows):
    result = {}
    for level in ("qlevel", "pointlevel"):
        by = collect(rows, level)
        result[level] = {}
        for c in CLUES:
            bad = [v for _, v in by[c]["BAD"]]
            ok = [v for _, v in by[c]["OK"]]
            sb = stats(bad)
            so = stats(ok)
            entry = {"BAD": sb, "OK": so}
            if sb and so and sb["std"] is not None and so["std"] is not None:
                entry["sd_ratio_B_over_O"] = sb["std"] / so["std"] if so["std"] > 1e-12 else None
            else:
                entry["sd_ratio_B_over_O"] = None
            result[level][c] = entry
    return result


def main():
    data = {"meta": {"clues": CLUES, "label": "v4_label BAD/OK, UNJ/None skipped",
                     "levels": ["qlevel", "pointlevel"], "note": "组内散布对照，非显著性检验"}}
    for tag, path in (("p761", F761), ("p762", F762)):
        rows = load(path)
        data[tag] = build(rows)
    with open(OUT, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("written", OUT)
    for tag in ("p761", "p762"):
        for level in ("qlevel", "pointlevel"):
            print(tag, level)
            for c in CLUES:
                e = data[tag][level][c]
                b, o = e["BAD"], e["OK"]
                rb = None if not b else (round(b["std"], 4) if b["std"] is not None else None)
                ro = None if not o else (round(o["std"], 4) if o["std"] is not None else None)
                print("  ", c, "sd_B=", rb, "sd_O=", ro,
                      "ratio=", None if e["sd_ratio_B_over_O"] is None else round(e["sd_ratio_B_over_O"], 3))


if __name__ == "__main__":
    main()
