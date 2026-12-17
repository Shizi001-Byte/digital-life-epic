#!/usr/bin/env python3
# p780 跨链对照：v3(p761) vs v4 旧链重放(p762) 特征账一致性自查
# 纯本地静态读 jsonl，不调 API、不加载模型。
# 口径：按 qid 对齐；逐条比对 vp 点数、逐点 ent/top1_p/digit_lp_mean；
# 报告完全一致条数、逐点读数偏差分布、点数不一致条目。
# 注意：p762 replay=True，v4 是旧链重放；若两份读数同源复制，跨链对照结论须如实标注。
import json, os, statistics

BASE = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
F3 = os.path.join(BASE, "p761_value_points.jsonl")
F4 = os.path.join(BASE, "p762_value_points.jsonl")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "p780_crosschain.json")


def load(path):
    rows = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            rows[r["qid"]] = r
    return rows


def vp_sig(vp):
    return (vp.get("value"), vp.get("line"), vp.get("tok"))


def main():
    d3 = load(F3)
    d4 = load(F4)
    qids = sorted(set(d3) | set(d4))
    per = []
    n_point_exact = 0
    n_point_compared = 0
    ent_diff, t1_diff, dl_diff = [], [], []
    pts_missing = []
    count_mismatch = []

    for q in qids:
        r3 = d3.get(q)
        r4 = d4.get(q)
        if r3 is None or r4 is None:
            pts_missing.append(q)
            continue
        vp3, vp4 = r3.get("vp", []), r4.get("vp", [])
        row = {"qid": q, "n_vp3": len(vp3), "n_vp4": len(vp4),
               "label3": r3.get("label"), "label4": r4.get("v4_label"),
               "exact": True, "max_ent_diff": None, "max_t1_diff": None,
               "max_abs_dl_diff": None}
        if len(vp3) != len(vp4):
            count_mismatch.append(q)
            row["exact"] = False
        m = min(len(vp3), len(vp4))
        for i in range(m):
            a, b = vp3[i], vp4[i]
            if vp_sig(a) != vp_sig(b):
                row["exact"] = False
            de = abs(a["ent"] - b["ent"])
            dt = abs(a["top1_p"] - b["top1_p"])
            dd = abs(a["digit_lp_mean"] - b["digit_lp_mean"])
            ent_diff.append(de); t1_diff.append(dt); dl_diff.append(dd)
            n_point_compared += 1
            if de < 1e-9 and dt < 1e-9 and dd < 1e-9:
                n_point_exact += 1
            row["max_ent_diff"] = max(row["max_ent_diff"] or 0, de)
            row["max_t1_diff"] = max(row["max_t1_diff"] or 0, dt)
            row["max_abs_dl_diff"] = max(row["max_abs_dl_diff"] or 0, dd)
        per.append(row)

    def stats(x):
        if not x:
            return {"n": 0}
        return {"n": len(x), "max": round(max(x), 6),
                "median": round(statistics.median(x), 6),
                "mean": round(statistics.mean(x), 6)}

    summary = {
        "n_qids": len(qids),
        "n_point_compared": n_point_compared,
        "n_point_exact": n_point_exact,
        "pct_point_exact": round(n_point_exact / n_point_compared, 4) if n_point_compared else None,
        "count_mismatch_qids": count_mismatch,
        "missing_qids": pts_missing,
        "ent_diff": stats(ent_diff),
        "t1_diff": stats(t1_diff),
        "dl_diff": stats(dl_diff),
    }
    out = {"summary": summary, "per": per}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if count_mismatch:
        print("点数不一致 qid:", count_mismatch)


if __name__ == "__main__":
    main()
