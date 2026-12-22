# p917 题内相邻步突变强度 x 位置 x 标签分组静态普查（题级 + 相邻步两层，20 题，纯代码侧，无正则）
# 主线 B 命题：判决机制①「注意力弥散导致 logits 无步骤级特异性信号」。
#   887 做过 lag-1 自相关与整体差分，883 做过步序形状(flip/mono/oscillation)；本轮换一个聚焦口径——
#   把每题 vp 线索序列的相邻步跳变单独拎出来：平均步间跳变、最大单点跳变、跳变集中度(ratio)、
#   最大跳变位置比例。若 BAD 由局部突变驱动，max_jump / jump_ratio 应显著高于 OK；
#   若两组接近、无局部放大，则错题线索是全程弥散，不支持局部步骤特异定位。
# 载体：p761_value_points.jsonl（v3）、p762_value_points.jsonl（v4 replay）。
# 纳入：v4_label 可判（BAD->1/OK->0）；UNJ/None 单列不并入；任一槽位非有限跳过；vp 空题不出量。
# 线索槽位：ent / top1_p / digit_lp_mean。
# 口径：
#   每题 vp 按 (line, tok) 升序；序列 x[0..n-1] 取有限值；差分需要 n>=2。
#   adj = [abs(x[i]-x[i-1])]；mean_step=mean(adj)；max_jump=max(adj)；
#   jump_ratio=max_jump/mean_step（mean_step<=1e-12 记 None）；net_change=x[-1]-x[0]；
#   jump_pos=最大跳变相邻步下标 idx/(n-1)（0=最前步，1=最后步）。
#   题级特征按 BAD/OK 分组报 n/mean_B/mean_O/mean_diff/Cohen's d（pooled sd，nB<2 或 nO<2 记 None）。
#   相邻步层：每条 adj_diff 带题 id/标签/位置比例，分组报 mean/median/Cohen's d 与位置比例均值。
#   跨载体按 qid 配对题级 mean_step / max_jump。
# 不扫阈值、不做显著性推断；非有限跳过；n<4 不出组统计记 None；相邻步同题相关计数虚高；BAD 题少，d 不外推。
import json
import os
import statistics

REPORTS = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
FILES = {"p761": "p761_value_points.jsonl", "p762": "p762_value_points.jsonl"}
CLUES = ["ent", "top1_p", "digit_lp_mean"]
EPS = 1e-12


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
                "median_B": None, "median_O": None, "mean_diff": None, "cohens_d": None}
    mb, mo = statistics.mean(xb), statistics.mean(xo)
    ps = pooled_sd(xb, xo)
    d = None if ps is None else (mb - mo) / ps
    return {"nB": len(xb), "nO": len(xo), "mean_B": mb, "mean_O": mo,
            "median_B": statistics.median(xb), "median_O": statistics.median(xo),
            "mean_diff": mb - mo, "cohens_d": d}


def per_q_features(xs):
    # xs: 升序有限值序列；返回 dict 特征或 None（n<2）
    n = len(xs)
    if n < 2:
        return None
    adj = [abs(xs[i] - xs[i - 1]) for i in range(1, n)]
    mean_step = statistics.mean(adj)
    max_jump = max(adj)
    ratio = None if mean_step <= EPS else max_jump / mean_step
    idx_max = max(range(len(adj)), key=lambda i: adj[i])
    jump_pos = None if n <= 1 else idx_max / (n - 1)
    return {"mean_step": mean_step, "max_jump": max_jump, "jump_ratio": ratio,
            "net_change": xs[-1] - xs[0], "jump_pos": jump_pos,
            "n_seq": n, "adj": adj, "adj_pos": [i / (n - 1) for i in range(len(adj))]}


def build_records(rows):
    qrecs = []
    steprecs = []
    for r in rows:
        code = code_label(r.get("v4_label"))
        if code is None:
            continue
        qid = r.get("qid")
        vps = [vp for vp in (r.get("vp") or [])
               if all(finite_num(vp.get(c)) for c in CLUES)]
        vps.sort(key=lambda vp: (vp.get("line"), vp.get("tok")))
        qrec = {"qid": qid, "label": code, "feat": {}}
        for c in CLUES:
            xs = [vp.get(c) for vp in vps]
            feat = per_q_features(xs)
            qrec["feat"][c] = feat
            if feat is None:
                continue
            for k, adj in zip(feat["adj_pos"], feat["adj"]):
                steprecs.append({"qid": qid, "label": code, "clue": c,
                                  "adj": adj, "pos": k})
        qrecs.append(qrec)
    return qrecs, steprecs


QFEATS = ["mean_step", "max_jump", "jump_ratio", "net_change", "jump_pos"]


def qlevel_group(qrecs):
    out = {}
    for c in CLUES:
        out[c] = {}
        for f in QFEATS:
            by = {1: [], 0: []}
            for q in qrecs:
                feat = q["feat"][c]
                if feat is not None and finite_num(feat[f]):
                    by[q["label"]].append(feat[f])
            out[c][f] = group_stats(by)
    return out


def steplevel_group(steprecs):
    out = {}
    for c in CLUES:
        by = {1: [], 0: []}
        pos_by = {1: [], 0: []}
        for s in steprecs:
            if s["clue"] != c:
                continue
            if finite_num(s["adj"]):
                by[s["label"]].append(s["adj"])
            if finite_num(s["pos"]):
                pos_by[s["label"]].append(s["pos"])
        out[c] = {"adj": group_stats(by),
                  "jump_pos": {"nB": len(pos_by[1]), "nO": len(pos_by[0]),
                               "mean_pos_B": statistics.mean(pos_by[1]) if pos_by[1] else None,
                               "mean_pos_O": statistics.mean(pos_by[0]) if pos_by[0] else None}}
    return out


def cross_carrier(a, b):
    qa = {q["qid"]: q["feat"] for q in a}
    qb = {q["qid"]: q["feat"] for q in b}
    pairs = sorted(set(qa) & set(qb))
    out = {"n_paired": len(pairs), "clues": {}}
    for c in CLUES:
        rows = []
        for q in pairs:
            fa, fb = qa[q].get(c), qb[q].get(c)
            if fa is None or fb is None:
                continue
            ma, mb = fa["mean_step"], fb["mean_step"]
            ja, jb = fa["max_jump"], fb["max_jump"]
            if finite_num(ma) and finite_num(mb):
                rows.append({"qid": q, "same_mean_step": ma == mb,
                             "same_max_jump": ja == jb,
                             "mean_step_a": ma, "mean_step_b": mb,
                             "max_jump_a": ja, "max_jump_b": jb})
        out["clues"][c] = {"n_compared": len(rows),
                           "same_mean_step": sum(1 for x in rows if x["same_mean_step"]),
                           "same_max_jump": sum(1 for x in rows if x["same_max_jump"]),
                           "rows": rows}
    return out


def main():
    out = {"meta": {"carriers": list(FILES.keys()), "clues": CLUES, "features": QFEATS,
                    "note": "v4_label 可判纳入；UNJ/None 单列；差分需 n>=2；纯代码侧无正则；"
                            "不做显著性推断；相邻步同题相关计数虚高；BAD 题少，d 不外推泛化；"
                            "n_vp 小(0-7)突变强度噪声大，仅作静态形状普查"},
           "carriers": {}, "cross": {}}
    loaded = {}
    for key, fn in FILES.items():
        rows = load_jsonl(os.path.join(REPORTS, fn))
        qrecs, steprecs = build_records(rows)
        loaded[key] = (qrecs, steprecs)
        out["carriers"][key] = {"n_q": len(qrecs), "n_step": len(steprecs),
                                "qlevel": qlevel_group(qrecs),
                                "steplevel": steplevel_group(steprecs)}
    out["cross"] = cross_carrier(loaded["p761"][0], loaded["p762"][0])
    dst = os.path.join(REPORTS, "p917_step_jump_by_label.json")
    with open(dst, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("written", dst)
    for key in FILES:
        c = out["carriers"][key]
        print(key, "n_q", c["n_q"], "n_step", c["n_step"])
        for f in QFEATS:
            for cname in CLUES:
                g = c["qlevel"][cname][f]
                print("  q", f, cname, "nB", g["nB"], "nO", g["nO"],
                      "diff", round(g["mean_diff"], 4) if g["mean_diff"] is not None else None,
                      "d", round(g["cohens_d"], 3) if g["cohens_d"] is not None else None)
        for cname in CLUES:
            g = c["steplevel"][cname]["adj"]
            p = c["steplevel"][cname]["jump_pos"]
            print("  step", cname, "nB", g["nB"], "nO", g["nO"],
                  "diff", round(g["mean_diff"], 4) if g["mean_diff"] is not None else None,
                  "d", round(g["cohens_d"], 3) if g["cohens_d"] is not None else None,
                  "posB", round(p["mean_pos_B"], 3) if p["mean_pos_B"] is not None else None,
                  "posO", round(p["mean_pos_O"], 3) if p["mean_pos_O"] is not None else None)
    print("cross paired", out["cross"]["n_paired"])


if __name__ == "__main__":
    main()
