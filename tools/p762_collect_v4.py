# p762 落值点外部特征采集 v4（旧链重放，本地 7B；配对干净）
# 路线：C 路。修 PIT-1768：v3 温度 0.7 重新生成，特征来自新文本、标签锚旧链，配对错位。
# v4 不再采样：直接读 p514_chains.jsonl 的旧链 text 字段，eval 前向取 scores，特征与标签同一条文本。
# 标签主锚 v4（757 已核旧链 15/20）；本轮自算 label 仅记录对照。
# 纪律：n_ctx=2048，旧链 n_tok max 601 装得下；先 1 条冒烟防 OOM（PIT-1765）。
# 用法：python3 p762_collect_v4.py [时间预算秒] [条数上限] [首条冒烟?1/0]
import os, sys, json, re, time
import numpy as np
from llama_cpp import Llama

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, RG)
import q509_pool as QP

MODEL = "/sandboxdata/workspace/file/models/qwen2-7b-instruct-q4_k_m.gguf"
OLD_CHAINS = os.path.join(RG, "p514_chains.jsonl")
OUT = os.path.join(RG, "p762_value_points.jsonl")
V4_OK = {1, 3, 4, 5, 7, 8, 9, 10, 12, 13, 14, 16, 17, 18, 19}
V4_BAD = {0, 2, 6, 11, 15}
DIGIT_MASK = json.load(open(os.path.join(RG, "vocab_digit_mask.json")))["mask"]
DIGIT_IDX = [t for t, m in enumerate(DIGIT_MASK) if m]

LIMIT_S = float(sys.argv[1]) if len(sys.argv) > 1 else 900
N_LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 20
SMOKE = sys.argv[3] == "1" if len(sys.argv) > 3 else True

D = r'\$?\d[\d,]*(?:\.\d+)?'
CHAIN = re.compile(r'(' + D + r'(?:\s*[+\-*/xX×÷]\s*' + D + r')+)\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)')

def latex_clean(s):
    s = s.replace('\\times', '*').replace('\\cdot', '*').replace('\\div', '/')
    s = s.replace('×', '*').replace('÷', '/')
    for _ in range(4):
        s2 = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', s)
        if s2 == s: break
        s = s2
    s = re.sub(r'\\text\s*\{[^{}]*\}', ' ', s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}', r' \1 ', s)
    s = s.replace('\\$', '$').replace('\\%', '%')
    s = re.sub(r'\\\[|\\\]|\\\(|\\\)', ' ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s

def norm_final(s):
    s = latex_clean(s).replace('$', ' ').replace('{', ' ').replace('}', ' ').replace(',', ' ')
    return re.sub(r'\s+', ' ', s).strip()

def clean_num(s):
    return float(s.replace('$', '').replace(',', '').replace('%', '').strip())

def gold_final(ans):
    m = re.findall(r'####\s*(-?[\d,]+(?:\.\d+)?)', ans)
    return float(m[-1].replace(',', '')) if m else None

def model_final(text, steps):
    t = norm_final(text)
    for pat in [r'####\s*(-?[\d,]+(?:\.\d+)?)',
                r'\\boxed\s*\{([^}]*)\}',
                r'(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)',
                r'answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)']:
        ms = re.findall(pat, t, re.I)
        if ms:
            v = ms[-1].strip()
            if '/' in v: return None, 'fraction:' + v
            return float(v.replace(',', '')), 'marked'
    lines = [l for l in t.split('\n') if l.strip()]
    if lines:
        last = lines[-1]
        nums = re.findall(r'\d+(?:\.\d+)?', last)
        if nums and ('=' in last or 'answer' in last.lower()):
            return float(nums[-1]), 'last-line'
    if steps: return steps[-1]['v'], 'last-rhs'
    return None, 'none'

def model_steps(text):
    vals = []
    for n, line in enumerate(text.split('\n')):
        for m in CHAIN.finditer(latex_clean(line)):
            try: vals.append(dict(v=clean_num(m.group(2)), line=n+1))
            except: pass
    return vals

def feats(row):
    ls = row - row.max()
    p = np.exp(ls - np.log(np.exp(ls).sum()))
    ent = float(-(p * ls).sum())
    top1 = int(row.argmax())
    top1_p = float(p[top1])
    digit_lp = float(ls[DIGIT_IDX].mean()) if DIGIT_IDX else None
    return dict(ent=round(ent, 3), top1_p=round(top1_p, 4),
                top1_is_digit=bool(DIGIT_MASK[top1]),
                digit_lp_mean=round(digit_lp, 4) if digit_lp is not None else None)

def load_old():
    old = {}
    for l in open(OLD_CHAINS):
        l = l.strip()
        if l:
            r = json.loads(l)
            old[r["qid"]] = r["text"]
    return old

def main():
    old = load_old()
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            try: done.add(json.loads(l)["qid"])
            except: pass
    llm = Llama(model_path=MODEL, n_ctx=2048, n_batch=1024, logits_all=True, verbose=False)
    t0 = time.time(); n = 0
    for k in range(len(QP.pure)):
        if k in done or n >= N_LIMIT: continue
        if k not in old: continue
        if time.time() - t0 > LIMIT_S:
            print("time budget hit at qid", k, flush=True); break
        text = old[k]  # 旧链正文，不重新生成
        prompt = "Question: %s\nAnswer:" % QP.pure[k]["question"]
        full = prompt + text
        ids = llm.tokenize(full.encode(), add_bos=True, special=False)
        pieces = [llm.detokenize([i]).decode("utf-8", "ignore") for i in ids]
        cum = np.cumsum([len(p) for p in pieces])
        llm.reset(); llm.eval(ids)
        S = np.asarray(llm.scores)[:len(ids)].astype(np.float32)

        vps = []
        off = 0
        for li, line in enumerate(text.split('\n')):
            clean_line = latex_clean(line)
            for m in CHAIN.finditer(clean_line):
                rv = m.group(2)
                idx = line.find(rv)
                if idx < 0: continue
                char_idx = off + idx
                tok = int(np.searchsorted(cum, char_idx, side="left")) if char_idx > 0 else 0
                if tok >= len(S): continue
                vps.append(dict(value=clean_num(rv), line=li+1, tok=tok, **feats(S[tok])))
            off += len(line) + 1

        steps = model_steps(text)
        gf = gold_final(QP.pure[k]["answer"])
        mf, mt = model_final(text, steps)
        if mf is None and mt.startswith("fraction"):
            label = "UNJ"
        elif mf is not None and gf is not None and abs(mf - gf) < 1e-6:
            label = "OK"
        else:
            label = "BAD"
        v4lab = "OK" if k in V4_OK else ("BAD" if k in V4_BAD else "??")
        rec = dict(qid=k, n_vp=len(vps), label=label, v4_label=v4lab,
                   model_final=mf, gold_final=gf, model_final_method=mt,
                   replay=True, vp=vps)
        open(OUT, "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        n += 1
        print("q%d vp=%d label=%s v4=%s mf=%s gf=%s" % (k, len(vps), label, v4lab, mf, gf), flush=True)
        if SMOKE and n >= 1:
            print("smoke done, stop", flush=True); break
    print("batch n=%d wall=%.0fs" % (n, time.time() - t0))

if __name__ == "__main__":
    main()
