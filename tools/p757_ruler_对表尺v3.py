# p757 对表尺 v3：末值识别修正 + LCS 序列对齐（不用位置对表）
# 注意：本脚本的结论是“对表不可用”，保留是为了复现负结果，不要拿它当判据
import json, re, sys, os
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
    s = re.sub(r'\\text\s*\{[^{}]*\}',' ',s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}',r' \1 ',s)
    s = re.sub(r'\\[a-zA-Z]+',' ',s)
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
                v = float(m.group(2))
                try: ev = float(eval(m.group(1)))
                except Exception: ev = None
                vals.append(dict(v=v, line=n+1, expr=m.group(1).strip()[:40],
                                 arith_ok=(None if ev is None else abs(ev-v) < 1e-6)))
    return vals

def gold_vals(ans):
    return [float(v.replace(',','')) for _, v in re.findall(r'<<([^=<>]+)=([-\d,\.]+)>>', ans)]

FINAL_PAT = [
    (re.compile(r'####\s*(-?[\d,]+(?:\.\d+)?)'), 'hash'),
    (re.compile(r'(?:correct\s+)?answer\s+is:?\s*\$?\s*(-?[\d,]+(?:\.\d+)?)', re.I), 'answer-is'),
]
def model_final(text, steps):
    t = norm(text)
    for pat, tag in FINAL_PAT:
        ms = pat.findall(t)
        if ms: return float(ms[-1].replace(',','')), tag
    if steps: return steps[-1]['v'], 'last-rhs'
    return None, 'none'

def lcs_align(M, G):
    n, m = len(M), len(G)
    dp = [[0]*(m+1) for _ in range(n+1)]
    for i in range(n-1,-1,-1):
        for j in range(m-1,-1,-1):
            if abs(M[i]['v']-G[j]) < 1e-6: dp[i][j] = dp[i+1][j+1]+1
            else: dp[i][j] = max(dp[i+1][j], dp[i][j+1])
    i=j=0; pairs=[]; unm=[]; ung=[]
    while i<n and j<m:
        if abs(M[i]['v']-G[j]) < 1e-6:
            pairs.append((i,j)); i+=1; j+=1
        elif dp[i+1][j] >= dp[i][j+1]:
            unm.append(i); i+=1
        else:
            ung.append(j); j+=1
    unm += list(range(i,n)); ung += list(range(j,m))
    return pairs, unm, ung

rows=[json.loads(l) for l in open(R+'/p514_chains.jsonl')]; pure=q509_pool.pure
res=[]
for r in rows:
    q=r['qid']; G=gold_vals(pure[q]['answer']); M=model_steps(r['text'])
    mf,mtag=model_final(r['text'],M)
    pairs,unm,ung=lcs_align(M,G)
    res.append(dict(qid=q,nM=len(M),nG=len(G),mf=mf,mtag=mtag,gf=(G[-1] if G else None),
                    pairs=len(pairs),unm=[(M[i]['v'],M[i]['line'],M[i]['expr']) for i in unm],
                    ung=[G[j] for j in ung],
                    bad_arith=[(x['v'],x['line']) for x in M if x['arith_ok'] is False]))
print(json.dumps(res, ensure_ascii=False, indent=1))
