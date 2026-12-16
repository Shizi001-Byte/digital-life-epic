# p760 落值点正则 dry-run（静态，不跑模型）
# 对比旧 CHAIN 与新 CHAIN2 在现有 20 条 CoT 上的命中，看符号清洗后的覆盖
import json, re, sys

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
rows = [json.loads(l) for l in open(RG + "/p514_chains.jsonl")]

NUM_OLD = r'\d[\d,]*(?:\.\d+)?'
CHAIN_OLD = re.compile(r'(' + NUM_OLD + r'(?:\s*[+\-*/xX]\s*\(?\d[\d,]*(?:\.\d+)?\)?)+)\s*=\s*(' + NUM_OLD + r')')

# 数字允许前导 $，千分位逗号；操作符兼容 × ÷
D = r'\$?\d[\d,]*(?:\.\d+)?'
CHAIN_NEW = re.compile(
    r'(' + D + r'(?:\s*[+\-*/xX×÷]\s*' + D + r')+)\s*=\s*\$?(\d[\d,]*(?:\.\d+)?)'
)

def clean_num(s):
    return float(s.replace('$', '').replace(',', '').replace('%', '').strip())

def latex_clean(s):
    s = s.replace('\\times', '*').replace('\\cdot', '*').replace('\\div', '/').replace('\\div', '/')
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

tot_old = tot_new = tot_latex = 0
for r in rows:
    q = r['qid']; text = r['text']
    old = [m for line in text.split('\n') for m in CHAIN_OLD.finditer(line)]
    new = [m for line in text.split('\n') for m in CHAIN_NEW.finditer(line)]
    latex = [m for line in text.split('\n') for m in CHAIN_NEW.finditer(latex_clean(line))]
    tot_old += len(old); tot_new += len(new); tot_latex += len(latex)
    vals = []
    for m in latex:
        try: vals.append(clean_num(m.group(2)))
        except: vals.append(None)
    flag = '  <<< 仍 0' if len(latex) == 0 else ''
    print("q%-2d 旧=%d 裸新=%d 清洗后=%d 右值=%s%s" % (q, len(old), len(new), len(latex), vals, flag))
print("\n总命中 旧=%d 裸新=%d 清洗后=%d" % (tot_old, tot_new, tot_latex))
