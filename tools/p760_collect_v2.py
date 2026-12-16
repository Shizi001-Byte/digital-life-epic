# p760 落值点外部特征采集 v2（本地 7B；正则 v2：符号清洗 + LaTeX 剥离）
# 路线：C 路（落值点 + 答案级标签，特征全外部从 logits 算，禁止模型自报符号）
# v2 修正：759 骨架裸正则被 $/逗号/LaTeX 挤掉；本版先 latex_clean 识别，右值数字串回原行定位
# 输出：p760_value_points.jsonl，每条链一组落值点 + 答案标签
# 用法：python3 p760_collect_v2.py [时间预算秒] [条数上限]
import os, sys, json, re, time
import numpy as np
from llama_cpp import Llama

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, RG)
import q509_pool as QP

MODEL = "/sandboxdata/workspace/file/models/qwen2-7b-instruct-q4_k_m.gguf"
OUT = os.path.join(RG, "p760_value_points.jsonl")
DIGIT_MASK = json.load(open(os.path.join(RG, "vocab_digit_mask.json")))["mask"]
DIGIT_IDX = [t for t, m in enumerate(DIGIT_MASK) if m]

LIMIT_S = float(sys.argv[1]) if len(sys.argv) > 1 else 900
N_LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 20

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
    s = s.replace('\\[', ' ').replace('\\]', ' ').replace('\\(', ' ').replace('\\)', ' ')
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

def main():
    done = set()
    if os.path.exists(OUT):
        for l in open(OUT):
            try: done.add(json.loads(l)["qid"])
            except: pass
    llm = Llama(model_path=MODEL, n_ctx=2048, n_batch=1024, logits_all=True, verbose=False)
    t0 = time.time(); n = 0
    for k in range(len(QP.pure)):
        if k in done or n >= N_LIMIT: continue
        if time.time() - t0 > LIMIT_S:
            print("time budget hit at qid", k, flush=True); break
        q = QP.pure[k]["question"]
        prompt = "Question: %s\nAnswer:" % q
        try:
            o = llm.create_completion(prompt, max_tokens=520, temperature=0.7, top_p=0.9,
                                      top_k=40, stop=["\nQuestion:", "\n\nQuestion"], echo=False)
        except Exception as e:
            print("gen fail", k, e, flush=True); break
        text = o["choices"][0]["text"]
        full = prompt + text
        ids = llm.tokenize(full.encode(), add_bos=True, special=False)
        pieces = [llm.detokenize([i]).decode("utf-8", "ignore") for i in ids]
        cum = np.cumsum([len(p) for p in pieces])
        llm.reset(); llm.eval(ids)
        S = np.asarray(llm.scores)[:len(ids)].astype(np.float32)

        vps = []
        off = 0  # 字符偏移（相对 text）
        for li, line in enumerate(text.split('\n')):
            clean_line = latex_clean(line)
            for m in CHAIN.finditer(clean_line):
                rv = m.group(2)
                # 右值数字串回原行定位（数字串不被清洗改动，已 dry-run 验证 71/71 可定位）
                idx = line.find(rv)
                if idx < 0:
                    continue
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
        rec = dict(qid=k, n_vp=len(vps), label=label, model_final=mf,
                   gold_final=gf, model_final_method=mt, vp=vps)
        open(OUT, "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        n += 1
        print("q%d vp=%d label=%s mf=%s gf=%s" % (k, len(vps), label, mf, gf), flush=True)
    print("batch n=%d wall=%.0fs" % (n, time.time() - t0))

if __name__ == "__main__":
    main()
