# p915 三线索二值化联合模式枚举静态普查（题级 + 单点两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制③后半「6 位硬二值化后共线性导致有效维度不足 2」。
#   874/886/905 从相关与互信息侧证共线，914 在连续向量空间做联合分类也无增益。
#   本轮换到硬二值化端：把三线索按全样本中位数切成 3-bit 模式，枚举 8 格占用与标签纯度——
#   看连续空间塌缩到几格、BAD 是否被混在 OK 主导格内（模式不可分）。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   题级 fmean[c] = vp 内有限值均值；单点层取每个 vp 的槽位值。
#   二值化：本层全样本中位数，x>med -> 1，等于中位记 0（对齐 906 口径）。
#   模式 = (ent, top1_p, dlp) 三位串，共 8 格；每格报 count/bad/ok/纯度。
#   汇总：occupied 模式数、含 BAD 模式数、混合模式（BAD/OK 同在）数、落在混合格的 BAD 数、
#         纯 BAD 模式数、落在 OK 主导格内的 BAD 数。
#   跨载体按 qid 配对题级模式一致率。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出量记 None；单点层同题多点相关，计数虚高。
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


def finite_num(x):
    if x is None or isinstance(x, bool):
        return False
    if not isinstance(x, (int, float)):
        return False
    if x != x or abs(x) == float("inf"):
        return False
    return True


def median(vals):
    vals = sorted(vals)
    n = len(vals)
    if n == 0:
        return None
    mid = n // 2
    if n % 2 == 1:
        return vals[mid]
    return (vals[mid - 1] + vals[mid]) / 2


def binarize(x, med):
    return 1 if x > med else 0


def pattern_of(row_vec, meds):
    bits = []
    for c, med in zip(CLUES, meds):
        v = row_vec[c]
        if not finite_num(v):
            return None
        bits.append(str(binarize(v, med)))
    return "".join(bits)


def build_layer(records):
    # records: list of dict {vec: {c:v}, label:1/0, qid}
    meds = [median([r["vec"][c] for r in records]) for c in CLUES]

    if len(records) < 4:
        return {"note": "n<4 不出量", "n": len(records)}

    modes = {}
    for r in records:
        lab = r["label"]
        tag = r["qid"]
        pat = pattern_of(r["vec"], meds)
        if pat is None:
            continue
        slot = modes.setdefault(pat, {"count": 0, "bad": 0, "ok": 0, "tags": []})
        slot["count"] += 1
        slot["tags"].append(tag)
        if lab == 1:
            slot["bad"] += 1
        else:
            slot["ok"] += 1

    table = {}
    mixed = []
    bad_pure = []
    bad_in_mixed = 0
    bad_in_ok_dom = 0
    for pat, slot in modes.items():
        purity = slot["bad"] / slot["count"] if slot["count"] else None
        table[pat] = {"count": slot["count"], "bad": slot["bad"], "ok": slot["ok"],
                       "bad_purity": purity, "tags": slot["tags"]}
        if slot["bad"] > 0 and slot["ok"] > 0:
            mixed.append(pat)
            bad_in_mixed += slot["bad"]
        if slot["bad"] > 0 and slot["ok"] == 0:
            bad_pure.append(pat)
        if slot["bad"] > 0 and slot["ok"] > slot["bad"]:
            bad_in_ok_dom += slot["bad"]

    n_bad = sum(s["bad"] for s in modes.values())
    return {
        "n": len(records),
        "n_bad": n_bad,
        "meds": dict(zip(CLUES, meds)),
        "occupied_patterns": sorted(modes.keys()),
        "n_occupied": len(modes),
        "n_pattern_with_bad": sum(1 for s in modes.values() if s["bad"] > 0),
        "mixed_patterns": sorted(mixed),
        "n_mixed": len(mixed),
        "bad_in_mixed": bad_in_mixed,
        "bad_pure_patterns": sorted(bad_pure),
        "n_bad_pure": len(bad_pure),
        "bad_in_ok_dominant": bad_in_ok_dom,
        "table": table,
    }


def collect(rows):
    qrecs = []
    precs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        vps = r.get("vp") or []
        fmean = {}
        ok_q = True
        for c in CLUES:
            vals = [vp.get(c) for vp in vps if finite_num(vp.get(c))]
            if not vals:
                ok_q = False
                break
            fmean[c] = statistics.mean(vals)
        if ok_q:
            qrecs.append({"vec": fmean, "label": code, "qid": qid})
        for vp in vps:
            if all(finite_num(vp.get(c)) for c in CLUES):
                precs.append({"vec": {c: vp.get(c) for c in CLUES},
                             "label": code, "qid": qid})
    return qrecs, precs


def per_carrier(rows):
    qrecs, precs = collect(rows)
    out = {"n_q": len(qrecs), "n_point": len(precs)}
    if len(qrecs) >= 4:
        out["qlevel"] = build_layer(qrecs)
    else:
        out["qlevel"] = {"note": "n<4 不出量"}
    if len(precs) >= 4:
        out["pointlevel"] = build_layer(precs)
    else:
        out["pointlevel"] = {"note": "n<4 不出量"}
    return out


def cross_carrier(a, b):
    # 题级模式按 qid 配对
    def qpat(layer):
        m = {}
        table = layer.get("qlevel", {}).get("table", {})
        for pat, slot in table.items():
            for tag in slot["tags"]:
                m[tag] = pat
        return m

    pa, pb = qpat(a), qpat(b)
    pairs = []
    match = 0
    for q in sorted(set(pa) & set(pb)):
        same = pa[q] == pb[q]
        match += 1 if same else 0
        pairs.append({"qid": q, "pat_a": pa[q], "pat_b": pb[q], "pattern_match": same})
    return {"n_paired": len(pairs), "n_pattern_match": match,
            "match_rate": None if not pairs else match / len(pairs), "pairs": pairs}


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES,
                    "note": "v4_label 可判纳入；UNJ/None 单列；中位数二值化等于中位记 0；纯代码侧无正则；"
                            "不做显著性推断；单点层同题多点相关计数虚高"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        loaded[key] = rows
        out["carriers"][key] = per_carrier(rows)
    out["cross"] = cross_carrier(out["carriers"]["p761"], out["carriers"]["p762"])
    dst = os.path.join(REPORTS, "p915_pattern_enumeration.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        c = out["carriers"][key]
        print(key, "n_q", c["n_q"], "n_point", c["n_point"])
        for lv in ("qlevel", "pointlevel"):
            L = c[lv]
            if "table" not in L:
                print("  ", lv, L)
                continue
            print("  ", lv, "occupied", L["n_occupied"], "with_bad", L["n_pattern_with_bad"],
                  "mixed", L["n_mixed"], "bad_in_mixed", L["bad_in_mixed"],
                  "bad_pure", L["n_bad_pure"], "bad_in_ok_dom", L["bad_in_ok_dominant"])
            for pat in sorted(L["table"].keys()):
                t = L["table"][pat]
                print("      ", pat, "count", t["count"], "bad", t["bad"], "ok", t["ok"],
                      "purity", round(t["bad_purity"], 3))
    print("cross paired", out["cross"]["n_paired"], "pattern_match", out["cross"]["n_pattern_match"],
          "rate", round(out["cross"]["match_rate"], 4) if out["cross"]["match_rate"] is not None else None)


if __name__ == "__main__":
    main()
