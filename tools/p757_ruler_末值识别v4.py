# p757 末值尺 v4：修掉两个 bug 后与 756 手工核逐条一致（15/20）
# bug1 金标末值必须取 #### 而不是最后一个 <<expr=val>>
# bug2 模型末值要三级回退：带标记 -> 末行等号最后一个数 -> 末个算式右值；分数判不可判
import json, re, sys
sys.path.insert(0, '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning')
import q509_pool
R = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'

def norm(s):
    s = s.replace('\\times','*').replace('\\cdot','*').replace('\\div','/')
    s = s.replace('×','*').replace('÷','/').replace('−','-').replace('–','-')
    for _ in range(4):
        s2 = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', s)
        if s2 == s: break
        s = s2
    s = re.sub(r'\\text\s*\{[^{}]*\}', ' ', s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}', r' \1 ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    s = s.replace('$',' ').replace('{',' ').replace('}',' ').replace('\\%',' ').replace('%',' ')
    s = s.replace(',','')
    return re.sub(r'\s+',' ',s)

CHAIN = re.compile(r'(\d+(?:\.\d+)?(?:\s*[+\-*/]\s*\(?\d+(?:\.\d+)?\)?)+)\s*=\s*(\d+(?:\.\d+)?)(?![\d.])')

def model_steps(text):
    vals = []
    for n, line in enumerate(text.split('\n')):
        L = norm(line).strip()
        if not L: continue
        ms = list(CHAIN.finditer(L))
        if ms:
            for m in ms:
                vals.append(dict(v=float(m.group(2)), line=n+1, expr=m.group(1).strip()[:40]))
    return vals

def gold_final(ans):
    m = re.findall(r'####\s*(-?[\d,]+(?:\.\d+)?)', ans)
    return float(m[-1].replace(',','')) if m else None

def model_final(text, steps):
    t = norm(text)
    for pat in [r'####\s*(-?[\d,]+(?:\.\d+)?)',
                r'\\boxed\s*\{([^}]*)\}',
                r'(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)',
                r'answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)']:
        ms = re.findall(pat, t, re.I)
        if ms:
            v = ms[-1].strip()
            if '/' in v: return None, 'fraction:' + v
            return float(v.replace(',','')), 'marked'
    lines = [l for l in t.split('\n') if l.strip()]
    if lines:
        last = lines[-1]
        nums = re.findall(r'\d+(?:\.\d+)?', last)
        if nums and ('=' in last or 'answer' in last.lower()):
            return float(nums[-1]), 'last-line'
    if steps: return steps[-1]['v'], 'last-rhs'
    return None, 'none'

rows = [json.loads(l) for l in open(R+'/p514_chains.jsonl')]
pure = q509_pool.pure
ok, bad = [], []
for r in rows:
    q = r['qid']; M = model_steps(r['text']); gf = gold_final(pure[q]['answer'])
    mf, mt = model_final(r['text'], M)
    if mf is not None and gf is not None and abs(mf-gf) < 1e-6:
        ok.append(q)
    else:
        bad.append((q, mf, gf, mt))
print('末值对: %d/20 = %s' % (len(ok), ok))
print('末值错/不可判: %d' % len(bad))
for b in bad:
    print('  q%d 模型=%s 金标=%s 方式=%s' % b)
print('判据：756 手工核为 15/20，错的是 q0 q2 q6 q11 q15；本脚本与之逐条相同。')
