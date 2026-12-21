# p873 vp repeat structure audit (round 873)
# Pure code-side static ledger. No regex fencing replica; vp values come off disk.
# Audit: repeated vp values per question per carrier, line-number spacing,
# same-line crowding, tail-repeat location, mf/gf hit occurrence, two-carrier
# structure comparison. v4 line text sourced from p514 chains; v3 text absent.
import json, os, sys

REP = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
OUT = os.path.dirname(os.path.abspath(__file__))
EPS = 1e-6

def load(name):
    rows = []
    with open(os.path.join(REP, name)) as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows

def v4_text_map():
    m = {}
    for d in load("p514_chains.jsonl"):
        m[d["qid"]] = d["text"].split("\n")
    return m

def group_repeats(vp):
    # cluster by value within EPS; preserve vp order
    groups = []
    for idx, v in enumerate(vp):
        placed = False
        for g in groups:
            if abs(g["value"] - v["value"]) <= EPS:
                g["occ"].append({"idx": idx, "value": v["value"],
                                 "line": v["line"], "tok": v["tok"]})
                placed = True
                break
        if not placed:
            groups.append({"value": v["value"],
                           "occ": [{"idx": idx, "value": v["value"],
                                    "line": v["line"], "tok": v["tok"]}]})
    return [g for g in groups if len(g["occ"]) >= 2]

def spacing(occ):
    lines = [o["line"] for o in occ]
    gaps = [lines[i + 1] - lines[i] for i in range(len(lines) - 1)]
    same_line = all(x == lines[0] for x in lines)
    return {"lines": lines, "gaps": gaps, "same_line": same_line,
            "adjacent": any(g == 1 for g in gaps)}

def hit_occ(groups, target):
    if target is None:
        return None
    for g in groups:
        for o in g["occ"]:
            if abs(o["value"] - target) <= EPS:
                return o["idx"]
    return None

def analyze(rows, text_map, carrier):
    per = {}
    for d in rows:
        qid = d["qid"]
        vp = d.get("vp") or []
        groups = group_repeats(vp)
        line_text = None
        if carrier == "v4" and qid in text_map:
            line_text = text_map[qid]
        grp_out = []
        for g in groups:
            sp = spacing(g["occ"])
            grp_out.append({
                "value": g["value"], "count": len(g["occ"]),
                "occ": g["occ"], "spacing": sp,
                "tail_ratio": round(g["occ"][-1]["idx"] / (len(vp) - 1), 4) if len(vp) > 1 else 0.0,
                "mf_hit_idx": hit_occ([g], d["model_final"]),
                "gf_hit_idx": hit_occ([g], d["gold_final"]),
                "line_text": [line_text[o["line"] - 1].strip()[:100]
                              if line_text and 0 < o["line"] <= len(line_text) else None
                              for o in g["occ"]],
            })
        all_lines = [v["line"] for v in vp]
        per[qid] = {
            "n_vp": len(vp), "method": d.get("model_final_method"),
            "mf": d["model_final"], "gf": d["gold_final"],
            "all_same_line": len(set(all_lines)) <= 1 if all_lines else None,
            "repeat_groups": grp_out,
        }
    return per

def compare(a, b):
    out = {}
    for qid in sorted(set(a) | set(b)):
        ga = {round(x["value"], 6) for x in a[qid]["repeat_groups"]}
        gb = {round(x["value"], 6) for x in b[qid]["repeat_groups"]}
        la = [o["line"] for g in a[qid]["repeat_groups"] for o in g["occ"]]
        lb = [o["line"] for g in b[qid]["repeat_groups"] for o in g["occ"]]
        out[qid] = {"repeat_set_match": ga == gb,
                    "line_seq_match": la == lb,
                    "v3_repeat": sorted(ga), "v4_repeat": sorted(gb)}
    return out

def main():
    text_map = v4_text_map()
    v3 = analyze(load("p761_value_points.jsonl"), text_map, "v3")
    v4 = analyze(load("p762_value_points.jsonl"), text_map, "v4")
    cmp = compare(v3, v4)

    def count_repeat(per):
        return {str(q): len(v["repeat_groups"]) for q, v in per.items() if v["repeat_groups"]}

    summary = {
        "carriers": {"v3": "p761_value_points.jsonl", "v4": "p762_value_points.jsonl"},
        "questions": len(v3),
        "v3_repeat_qids": sorted(count_repeat(v3)),
        "v4_repeat_qids": sorted(count_repeat(v4)),
        "repeat_group_count": {"v3": sum(len(v["repeat_groups"]) for v in v3.values()),
                               "v4": sum(len(v["repeat_groups"]) for v in v4.values())},
        "same_line_crowding": {
            "v3": [q for q, v in v3.items() if v["all_same_line"]],
            "v4": [q for q, v in v4.items() if v["all_same_line"]],
        },
        "two_carrier_compare": cmp,
    }
    result = {"summary": summary, "v3": v3, "v4": v4}
    with open(os.path.join(OUT, "p873_vp_repeat_structure.json"), "w") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
