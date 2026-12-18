# p809_dedup_probe.py
# 块到处的合并计数静态试跑（对应景华1917：块不是处，按块计数会重复记）
# 口径：块=单个候选点（line+val）；处=题内同一 val 合并；一处内任一块命中即该处命中。
# 三口径过滤沿用 808：P0 全采；P1 剔围栏内；P2 剔围栏且只留末值层（final_match）。
# 纯本地静态读 808 json，不加载模型、不花 API、不写回采集脚本、不改变现有标签。

import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "..", "p808", "p808_isolation_probe.json")
OUT = os.path.join(BASE, "p809_dedup_probe.json")

# 808 summary 对账基准（来自 p808_isolation_probe.json 的 summary）
BENCH = {"P0_all": 90, "P1_drop_fence": 87, "P2_drop_fence_final_only": 22}


def keep(c, caliber):
    if caliber == "P0":
        return True
    if caliber == "P1":
        return not c.get("in_fence", False)
    if caliber == "P2":
        return (not c.get("in_fence", False)) and c.get("final_match", False)
    raise ValueError(caliber)


def main():
    with open(SRC, encoding="utf-8") as f:
        data = json.load(f)
    rows = data["rows"]

    result = {"calibers": {}, "dup_details": [], "reconcile": []}

    for caliber in ["P0", "P1", "P2"]:
        block_n = 0
        spot_n = 0
        block_eq_model = 0
        block_eq_gold = 0
        block_final = 0
        spot_eq_model = 0
        spot_eq_gold = 0
        spot_final = 0

        for r in rows:
            cands = [c for c in r["candidates"] if keep(c, caliber)]
            block_n += len(cands)

            # 按 val 合并成处
            spots = {}
            for c in cands:
                key = c["val"]
                spots.setdefault(key, []).append(c)

            spot_n += len(spots)
            for val, members in spots.items():
                if any(m["eq_model"] for m in members):
                    spot_eq_model += 1
                if any(m["eq_gold"] for m in members):
                    spot_eq_gold += 1
                if any(m["final_match"] for m in members):
                    spot_final += 1

            for c in cands:
                block_eq_model += int(c["eq_model"])
                block_eq_gold += int(c["eq_gold"])
                block_final += int(c["final_match"])

            # 同值多候选明细
            for val, members in spots.items():
                if len(members) > 1:
                    result["dup_details"].append({
                        "qid": r["qid"],
                        "val": val,
                        "block_count": len(members),
                        "lines": [m["line"] for m in members],
                        "eq_model": any(m["eq_model"] for m in members),
                        "eq_gold": any(m["eq_gold"] for m in members),
                        "final_match": any(m["final_match"] for m in members),
                        "caliber": caliber,
                    })

        dup = block_n - spot_n
        result["calibers"][caliber] = {
            "block_n": block_n,
            "spot_n": spot_n,
            "dup_block_count": dup,
            "dup_ratio": round(dup / block_n, 4) if block_n else 0,
            "block_eq_model": block_eq_model,
            "spot_eq_model": spot_eq_model,
            "block_eq_gold": block_eq_gold,
            "spot_eq_gold": spot_eq_gold,
            "block_final": block_final,
            "spot_final": spot_final,
        }

    # 对账：块总数须与 808 summary 一致
    for caliber, bench_key in [("P0", "P0_all"), ("P1", "P1_drop_fence"), ("P2", "P2_drop_fence_final_only")]:
        got = result["calibers"][caliber]["block_n"]
        result["reconcile"].append({
            "caliber": caliber,
            "bench": BENCH[bench_key],
            "got": got,
            "match": got == BENCH[bench_key],
        })

    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    # 落盘三要件自检：写出后再读回，确认非空、可解析、对账一致
    with open(OUT, encoding="utf-8") as f:
        reback = json.load(f)
    assert os.path.getsize(OUT) > 0, "输出为空壳"
    for rec in reback["reconcile"]:
        assert rec["match"], "块总数与 808 summary 对账不一致: %s" % rec["caliber"]

    print(json.dumps(result["calibers"], ensure_ascii=False, indent=1))
    print("reconcile:", json.dumps(result["reconcile"], ensure_ascii=False))
    print("dup details n:", len(result["dup_details"]))


if __name__ == "__main__":
    main()
