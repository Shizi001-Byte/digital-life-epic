# p888_extreme_position.py
# 不确定极值点位置静态普查：每题最不确定的点（ent 最高 / top1_p 最低 / dlp 最低）落在哪一步。
# 对应判决③「注意力弥散导致 logits 无步骤级特异性」：若不确定峰值集中在末步（答案步），
# 有步骤意义；若散乱在前中后任意步，是弥散。纯静态现象分层，不升格机制结论。
# 纯代码侧统计，无 re 调用；非有限跳过；n<3 单列 excluded（位置无信息量）。
import json, os, math, statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "dlp"]
FIELD = {"dlp": "digit_lp_mean"}
# 不确定方向：ent 越高越不确定（max），top1_p 越低越不确定（min），dlp 越负越不确定（min）
EXTREME_DIR = {"ent": "max", "top1_p": "min", "dlp": "min"}


def load(fn):
    rows = []
    for line in open(os.path.join(REPORTS, fn), encoding="utf-8"):
        line = line.strip()
        if line:
            rows.append(json.loads(line))
    return rows


def finite(v):
    try:
        return v is not None and math.isfinite(float(v))
    except (TypeError, ValueError):
        return False


def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def rankdata(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return None
    mx, my = mean(xs), mean(ys)
    sx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    sy = math.sqrt(sum((y - my) ** 2 for y in ys))
    if sx == 0 or sy == 0:
        return None
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return cov / (sx * sy)


def spearman(xs, ys):
    if len(xs) < 3:
        return None
    rx, ry = rankdata(xs), rankdata(ys)
    return pearson(rx, ry)


def clue(vp, c):
    return vp.get(FIELD.get(c, c))


def label_code(row, own):
    lab = row["label"] if own == "p761" else row["v4_label"]
    if lab == "BAD":
        return 1
    if lab == "OK":
        return 0
    return None


def summarize(vals):
    vals = [v for v in vals if finite(v)]
    if not vals:
        return {"n": 0}
    s = sorted(vals)
    return {
        "n": len(s),
        "median": statistics.median(s),
        "mean": mean(s),
        "q1": s[len(s) // 4],
        "q3": s[len(s) * 3 // 4],
    }


result = {}
for carrier, fn in FILES.items():
    rows = load(fn)
    layer = {"excluded": [], "by_q": {}, "by_clue": {}, "by_label": {}, "qlevel_spearman": {}}
    per_q = {}

    for r in rows:
        qid = r["qid"]
        order = sorted(r["vp"], key=lambda v: (v.get("line") or 0, v.get("tok") or 0))
        n = len(order)
        rec = {"n": n, "label": r["label"], "v4_label": r["v4_label"], "extremes": {}}
        if n < 3:
            layer["excluded"].append(qid)
            per_q[qid] = rec
            continue

        lines = [v.get("line") for v in order]
        lmin, lmax = min(lines), max(lines)
        span = lmax - lmin

        for c in CLUES:
            vals = [clue(v, c) for v in order]
            if not all(finite(x) for x in vals):
                rec["extremes"][c] = {"n": n, "note": "non_finite"}
                continue
            if EXTREME_DIR[c] == "max":
                idx = max(range(n), key=lambda i: vals[i])
            else:
                idx = min(range(n), key=lambda i: vals[i])
            v = order[idx]
            line = v.get("line")
            rpos = 0.5 if span == 0 else (line - lmin) / span
            if line == lmax:
                pos = "last"
            elif line == lmin:
                pos = "first"
            else:
                pos = "mid"
            rec["extremes"][c] = {
                "n": n,
                "idx": idx,
                "line": line,
                "r": rpos,
                "pos": pos,
                "value": v.get("value"),
                "clue_val": vals[idx],
            }
        per_q[qid] = rec

    layer["by_q"] = per_q

    # 题级汇总（按线索）：极值位置 r 分布、末步占比
    for c in CLUES:
        rs, last_share, recs = [], [], []
        for qid, rec in per_q.items():
            e = rec["extremes"].get(c, {})
            if "r" in e:
                rs.append(e["r"])
                last_share.append(1.0 if e["pos"] == "last" else 0.0)
                recs.append((qid, rec, e))
        layer["by_clue"][c] = {
            "r": summarize(rs),
            "last_share": mean(last_share) if last_share else None,
            "first_share": mean(1.0 if rec["extremes"][c]["pos"] == "first" else 0.0
                                for _, rec, e in recs) if recs else None,
        }

        # 分组：BAD / OK（own 标签，UNJ 跳过）
        groups = {"BAD": [], "OK": []}
        xs_r, ys_lab = [], []
        for qid, rec, e in recs:
            code = label_code(rec, carrier)
            if code is None:
                continue
            groups["BAD" if code == 1 else "OK"].append(e["r"])
            xs_r.append(e["r"])
            ys_lab.append(code)
        layer["by_label"][c] = {
            "BAD": summarize(groups["BAD"]),
            "OK": summarize(groups["OK"]),
        }
        layer["qlevel_spearman"][c] = spearman(xs_r, ys_lab)

    result[carrier] = layer

# 跨载体：同 qid 三线索极值 line / r 比对
cross = {}
rows761 = {r["qid"]: r for r in load(FILES["p761"])}
rows762 = {r["qid"]: r for r in load(FILES["p762"])}
for qid in sorted(set(rows761) & set(rows762)):
    # 从 result 取 per_q
    ra = result["p761"]["by_q"][qid]["extremes"]
    rb = result["p762"]["by_q"][qid]["extremes"]
    cmp = {}
    for c in CLUES:
        ea, eb = ra.get(c, {}), rb.get(c, {})
        if "line" in ea and "line" in eb:
            cmp[c] = {"line_match": ea["line"] == eb["line"],
                      "r_match": abs(ea["r"] - eb["r"]) < 1e-9,
                      "line_761": ea["line"], "line_762": eb["line"]}
        else:
            cmp[c] = {"note": "excluded"}
    cross[qid] = cmp

result["cross"] = cross

# 跨载体一致计数
agree = {}
for c in CLUES:
    pairs = [v[c] for v in cross.values() if "line_match" in v[c]]
    agree[c] = {"n": len(pairs),
                "line_match": sum(1 for p in pairs if p["line_match"]),
                "disagree": [q for q, v in cross.items() if "line_match" in v[c] and not v[c]["line_match"]]}
result["cross_agree"] = agree

out = os.path.join(os.path.dirname(__file__), "p888_extreme_position.json")
with open(out, "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=2)

# 控制台摘要
for carrier in FILES:
    L = result[carrier]
    print(f"== {carrier} 纳入题 {len(L['by_q']) - len(L['excluded'])} excluded {L['excluded']}")
    for c in CLUES:
        bc = L["by_clue"][c]
        print(f"  {c}: r median {bc['r'].get('median')} mean {bc['r'].get('mean')} "
              f"last_share {bc['last_share']} spearman_vs_label {L['qlevel_spearman'][c]}")
        print(f"    BAD {L['by_label'][c]['BAD']}")
        print(f"    OK  {L['by_label'][c]['OK']}")
print("== cross agree:", agree)
