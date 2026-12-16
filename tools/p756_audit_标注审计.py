#!/usr/bin/env python3
# p756 标注审计：核 p514_chains.jsonl 20 条真实 CoT 的「首个错误步」标注可靠性
# 结论：脚本报错 4 条全假阳（精度0），末值错 5 条全漏报（召回0），n_steps 16/20 与实际行数不符。
# 依赖：q509_pool.py（qid 是 pure 下标，不是题本行号）、p514_chains.jsonl、gsm8k_test.jsonl
import json,re,sys
RG="/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0,RG)
import q509_pool as QP
rows=[json.loads(l) for l in open(RG+"/p514_chains.jsonl")]
NUM=r"\d[\d,]*(?:\.\d+)?"

def f(x):
    try:return float(str(x).replace(",","").replace("$","").replace("%","").strip())
    except:return None

def lastnum(t):
    m=re.findall(NUM,t)
    return f(m[-1]) if m else None

def chain_check(ln):
    """从行首整链取算式（全部操作数），不许倒抓末两个"""
    m=re.search(r"([\d,.$]+\s*(?:[+\-*/xX]\s*[\d,.$]+\s*)+)=\s*\$?([\d,.]+)",ln)
    if not m:return None
    ex=m.group(1); claim=m.group(2)
    s=re.sub(r"(?<=[\d)])\s*[xX]\s*","*",ex).replace(",","").replace("$","").strip()
    try:v=eval(s)
    except:return None
    z=f(claim)
    if z is None:return None
    return (ex.strip(),round(v,4),z,abs(v-z)<=1e-6+1e-6*abs(z))

out=[]
for r in rows:
    q=r["qid"]; g=QP.pure[q]["answer"]; gfin=lastnum(g.split("####")[-1])
    lines=[l.strip() for l in r["text"].split("\n") if l.strip()]
    mfin=lastnum(r["text"])
    ok=abs(mfin-gfin)<1e-6 if (mfin is not None and gfin is not None) else False
    real=[(i+1,)+c for i,l in enumerate(lines) if (c:=chain_check(l)) and not c[3]]
    out.append(dict(q=q,ok=ok,mfin=mfin,gfin=gfin,rec_first=r["first_err"],rec_bad=r["n_bad"],
                    rec_steps=r["n_steps"],rec_line=r["n_steps_line"],nmlines=len(lines),real=real))
json.dump(out,open("audit_result2.json","w"),ensure_ascii=False,indent=1)
print("q 末值 金标 对 记录first 记录bad 真算错行 nsteps 行数")
for x in out:
    print(x["q"],x["mfin"],x["gfin"],x["ok"],x["rec_first"],x["rec_bad"],[r[0] for r in x["real"]],x["rec_steps"],x["nmlines"])
n=len(out); okt=sum(x["ok"] for x in out)
flag=[x for x in out if x["rec_first"] is not None]
print("末值对 %d/%d=%.2f"%(okt,n,okt/n))
print("脚本报错 %d，其中假阳 %d，真阳 %d"%(len(flag),sum(1 for x in flag if x["ok"]),sum(1 for x in flag if not x["ok"])))
print("末值错但没报错 %d/%d"%(sum(1 for x in out if not x["ok"] and x["rec_first"] is None),n-okt))
print("整链尺真算错 %d 处"%sum(len(x["real"]) for x in out))
print("n_steps 与行数不符 %d/%d"%(sum(1 for x in out if x["rec_steps"]!=x["nmlines"]),n))
