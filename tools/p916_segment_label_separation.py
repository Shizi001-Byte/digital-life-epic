# p916 步序分段(front/mid/back) x 标签分组线索分离度静态普查（题级 + 单点两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性信号，错误影响被弥散到后续所有 token」。
#   877/878 做题内趋势斜率与 LOO，890-892 做首/中/末相对题内均值偏移；本轮换一个口径——
#   把每题 vp 按步序分 front/mid/back 三段，分别跨题按 BAD/OK 分组看分离度：
#   若信号是全局累积弥散，BAD 偏离应在后段(back)放大；若三段分离度都弱且同向，则弥散、无步骤特异。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；段切：idx < n/3 front，idx < 2n/3 mid，其余 back（段内无点记 None）。
#   题级段均值 = 段内有限值均值；单点层取段内每个 vp 槽位值。
#   每组报 n / mean_B / mean_O / mean_diff(B-O) / Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   递进：每题 back-front 段差（两段都非 None），按组报 mean(diff)；跨载体按 qid 配对题级段均值方向。
# 不扫阈值、不做显著性推断；非有限跳过；段内不足不出量记 None；单点层同题多点相关，计数虚高。
import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
SEGS = ["front", "mid", "back"]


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


def segment_index(i, n):
    if n <= 0:
        return None
    if i < n / 3.0:
        return "front"
    if i < 2.0 * n / 3.0:
        return "mid"
    return "back"


def mean(vals):
    vals = [v for v in vals if finite_num(v)]
    if not vals:
        return None
    return statistics.mean(vals)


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
                "mean_diff": None, "cohens_d": None}
    mb, mo = statistics.mean(xb), statistics.mean(xo)
    ps = pooled_sd(xb, xo)
    d = None if ps is None else (mb - mo) / ps
    return {"nB": len(xb), "nO": len(xo), "mean_B": mb, "mean_O": mo,
            "mean_diff": mb - mo, "cohens_d": d}


def build_records(rows):
    # 返回 qlevel: {qid,label,seg_mean[c][seg]}；pointlevel: {qid,label,seg,vec}
    qrecs = []
    precs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        vps = [vp for vp in (r.get("vp") or []) if all(finite_num(vp.get(c)) for c in CLUES)]
        vps.sort(key=lambda vp: (vp.get("line"), vp.get("tok")))
        n = len(vps)
        seg_vec = {c: {s: [] for s in SEGS} for c in CLUES}
        for i, vp in enumerate(vps):
            seg = segment_index(i, n)
            if seg is None:
                continue
            for c in CLUES:
                seg_vec[c][seg].append(vp.get(c))
            precs.append({"qid": qid, "label": code, "seg": seg,
                          "vec": {c: vp.get(c) for c in CLUES}})
        qrec = {"qid": qid, "label": code, "seg_mean": {}}
        for c in CLUES:
            qrec["seg_mean"][c] = {s: mean(seg_vec[c][s]) for s in SEGS}
        qrecs.append(qrec)
    return qrecs, precs


def qlevel_sep(qrecs):
    out = {}
    for c in CLUES:
        out[c] = {}
        for s in SEGS:
            by = {1: [], 0: []}
            for q in qrecs:
                v = q["seg_mean"][c][s]
                if finite_num(v):
                    by[q["label"]].append(v)
            out[c][s] = group_stats(by)
    return out


def pointlevel_sep(precs):
    out = {}
    for c in CLUES:
        out[c] = {}
        for s in SEGS:
            by = {1: [], 0: []}
            for p in precs:
                if p["seg"] != s:
                    continue
                v = p["vec"][c]
                if finite_num(v):
                    by[p["label"]].append(v)
            out[c][s] = group_stats(by)
    return out


def progression(qrecs):
    # 每题 back-front 段差（两段都非 None），按组报均值
    out = {}
    for c in CLUES:
        by = {1: [], 0: []}
        for q in qrecs:
            b = q["seg_mean"][c]["back"]
            f = q["seg_mean"][c]["front"]
            if finite_num(b) and finite_num(f):
                by[q["label"]].append(b - f)
        out[c] = {"nB": len(by[1]), "nO": len(by[0]),
                  "mean_diff_B": statistics.mean(by[1]) if by[1] else None,
                  "mean_diff_O": statistics.mean(by[0]) if by[0] else None,
                  "back_minus_front_by_q": [
                      {"qid": q["qid"], "label": q["label"],
                       "diff": round(q["seg_mean"][c]["back"] - q["seg_mean"][c]["front"], 6)}
                      for q in qrecs
                      if finite_num(q["seg_mean"][c]["back"]) and finite_num(q["seg_mean"][c]["front"])]}
    return out


def cross_segment(a, b):
    # 题级段均值按 qid 配对，报各段各线索两载体段均值数值相等数
    def qmap(layer):
        return {q["qid"]: q["seg_mean"] for q in layer}
    qa, qb = qmap(a), qmap(b)
    pairs = sorted(set(qa) & set(qb))
    out = {"n_paired": len(pairs), "segments": {}}
    for s in SEGS:
        out["segments"][s] = {}
        for c in CLUES:
            same = 0
            rows = []
            for q in pairs:
                va, vb = qa[q][c][s], qb[q][c][s]
                if finite_num(va) and finite_num(vb):
                    same += 1 if va == vb else 0
                    rows.append({"qid": q, "a": va, "b": vb})
            out["segments"][s][c] = {"n_compared": len(rows), "n_equal": same}
    return out


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES, "segments": SEGS,
                    "note": "v4_label 可判纳入；UNJ/None 单列；段按步序索引三分；纯代码侧无正则；"
                            "不做显著性推断；单点层同题多点相关计数虚高；BAD 题少，d 不外推泛化"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        qrecs, precs = build_records(rows)
        loaded[key] = (qrecs, precs)
        out["carriers"][key] = {"n_q": len(qrecs), "n_point": len(precs),
                                "qlevel": qlevel_sep(qrecs),
                                "pointlevel": pointlevel_sep(precs),
                                "progression": progression(qrecs)}
    out["cross"] = cross_segment(loaded["p761"][0], loaded["p762"][0])
    dst = os.path.join(REPORTS, "p916_segment_label_separation.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        c = out["carriers"][key]
        print(key, "n_q", c["n_q"], "n_point", c["n_point"])
        for lv in ("qlevel", "pointlevel"):
            print("  ", lv)
            for cname in CLUES:
                for s in SEGS:
                    g = c[lv][cname][s]
                    print("      ", cname, s, "nB", g["nB"], "nO", g["nO"],
                          "diff", round(g["mean_diff"], 4) if g["mean_diff"] is not None else None,
                          "d", round(g["cohens_d"], 3) if g["cohens_d"] is not None else None)
        print("  progression back-front")
        for cname in CLUES:
            p = c["progression"][cname]
            print("      ", cname, "diff_B", round(p["mean_diff_B"], 4) if p["mean_diff_B"] is not None else None,
                  "diff_O", round(p["mean_diff_O"], 4) if p["mean_diff_O"] is not None else None)
    print("cross paired", out["cross"]["n_paired"])


if __name__ == "__main__":
    main()
