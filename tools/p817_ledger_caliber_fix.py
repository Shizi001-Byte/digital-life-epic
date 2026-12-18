# p817 台账补强与第三态口径修正
# 接景华1925两条提醒：台账补归属定/未定显式档；条目依据落位置；
# 第三态读数把异构0改标粒度不足不可观测，同形比例挂前20范围，不上提模型级。
# 纯本地静态，不加载模型，不调云端API。

import json, os, re, sys

BASE = os.path.dirname(os.path.abspath(__file__))
PREV = os.path.join(os.path.dirname(BASE), "p816")
ROOT = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data"
REP = os.path.join(ROOT, "reports", "gua_v2_reasoning")

def load_jsonl(path):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
    return out

def norm_num(s):
    if s is None:
        return None
    t = str(s).replace("$", "").replace(",", "").strip()
    try:
        return float(t)
    except ValueError:
        return None

def near(a, b, tol=1e-6):
    if a is None or b is None:
        return False
    return abs(a - b) <= tol

# v4 链正文（p514）
chains = {r["qid"]: r for r in load_jsonl(os.path.join(REP, "p514_chains.jsonl"))}

# 816 台账
ledger = load_jsonl(os.path.join(PREV, "p816_candidate_ledger.jsonl"))

def locate_line(qid, cand):
    """在 v4 正文里找含候选值的行，返回 (行号1起, 行片段)；找不到返回 (None, None)。"""
    ch = chains.get(qid)
    if not ch or not ch.get("text"):
        return None, None
    lines = ch["text"].split("\n")
    target = norm_num(cand)
    for i, ln in enumerate(lines, start=1):
        for tok in re.findall(r"\$?[\d,]+(?:\.\d+)?", ln):
            if near(norm_num(tok), target):
                return i, ln.strip()[:80]
    return None, None

out_ledger = []
warnings = []
for rec in ledger:
    qid = rec["qid"]
    cand = rec["cand"]
    checked = "已抽查" in rec["ownership"]
    anchor_status = "归属定·伴随量" if checked else "归属未定·候选待核"
    ln, frag = locate_line(qid, cand)
    if checked and ln is None:
        warnings.append("已抽查条目在v4正文未定位到行 q%d cand=%s" % (qid, cand))
    if ln is not None:
        basis_ref = "v4第%d行：%s" % (ln, frag)
    else:
        basis_ref = "位置待核：v4正文未定位到含该值的行"
    new = dict(rec)
    new["anchor_status"] = anchor_status
    new["basis_ref"] = basis_ref
    out_ledger.append(new)

# 三要件自检一：台账条数与两档计数
assert len(out_ledger) == 16, "台账条数应为16，实得%d" % len(out_ledger)
n_fixed = sum(1 for r in out_ledger if r["anchor_status"].startswith("归属定"))
n_open = sum(1 for r in out_ledger if r["anchor_status"].startswith("归属未定"))
assert n_fixed == 7 and n_open == 9, "档位计数不符 fixed=%d open=%d" % (n_fixed, n_open)

with open(os.path.join(BASE, "p817_candidate_ledger_v2.jsonl"), "w", encoding="utf-8") as f:
    for r in out_ledger:
        f.write(json.dumps(r, ensure_ascii=False) + "\n")

# 第三态口径修正
ts = json.load(open(os.path.join(PREV, "p816_thirdstate.json"), encoding="utf-8"))
assert len(ts["table"]) == 20, "对照表应为20，实得%d" % len(ts["table"])

revised = {
    "anchor": ts["anchor"],
    "summary": ts["summary"],
    "buckets": ts["buckets"],
    "table": ts["table"],
    "caliber_notes": {
        "both_bad_diff": "末值是单点标量，错法维度不可观测；0 不记为不存在，归粒度不足不可判，与第三型同性质。异构需多点结构才显形。",
        "both_bad_same": "4/20 仅为前20题内读数；题级档位不上提为模型级错误率或稳定坏习惯；同型重复是同一决策多次留痕，次数不等于独立样本量。",
        "v4_only_ok": "q14/q19 标签翻转，可校不稳，现阶段不归因哪端对。",
        "unjudgeable": "q11 分数形态尺子未双端对齐，不可判，不并入错值。"
    },
    "boundary": "pure 池前20顺序截断，纯算术为主；分档计数挂前20适用范围标签，扩池带seed随机抽再核。",
    "corrections_vs_816": [
        "816 both_bad_diff=0 原读作无异构；现改标粒度不足不可观测，不写不存在。",
        "816 双误同形判为同一坏习惯复现；现收口为题级档位，不上提模型级习惯，比例仅前20读数。"
    ]
}

with open(os.path.join(BASE, "p817_thirdstate_revised.json"), "w", encoding="utf-8") as f:
    json.dump(revised, f, ensure_ascii=False, indent=2)

# 三要件自检二：回读
chk = load_jsonl(os.path.join(BASE, "p817_candidate_ledger_v2.jsonl"))
assert len(chk) == 16
re2 = json.load(open(os.path.join(BASE, "p817_thirdstate_revised.json"), encoding="utf-8"))
assert len(re2["table"]) == 20
assert sum(re2["summary"].values()) == 20

print("台账16条：归属定7，归属未定9")
print("已抽查定位到行的条目：")
for r in out_ledger:
    if r["anchor_status"].startswith("归属定"):
        print("  q%d cand=%s -> %s" % (r["qid"], r["cand"], r["basis_ref"]))
print("待抽查条目：")
for r in out_ledger:
    if r["anchor_status"].startswith("归属未定"):
        print("  q%d cand=%s -> %s" % (r["qid"], r["cand"], r["basis_ref"]))
if warnings:
    print("WARNINGS:")
    for w in warnings:
        print("  ", w)
print("三要件自检通过：台账16、对照20、分档合计20")
