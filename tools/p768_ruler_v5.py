# p768 末值尺 v5：静态复核 last-line 取偏（标签校准）。
# 背景：767 把 q0/q2/q15 归为「last-line 取偏/口径偏差」。本轮回末行原文逐条核对：
#   尺子取偏（抠出的数 ≠ 末行自报数）vs 模型推理错（尺子忠实取数，模型漏步/口径）。
# 修复点（对比 collect_v4 / ruler_v4）：
#   1. 千分位逗号先删（collect_v4 把逗号换成空格，65,000 拆成 65/000，末段 000→0.0，即 PIT-1767 机制）；
#   2. answer 句优先走 marked 正则，不落 last-line；
#   3. 分数保持不可判；末行只在含 '=' 或 'answer' 时取末数。
# 纯静态：不加载模型，不调 API。数据 p514_chains.jsonl + p762_value_points.jsonl（v4 旧标签对照）。
import json, re, os, sys

RG = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
sys.path.insert(0, RG)
import q509_pool
PURE = q509_pool.pure

def latex_clean(s):
    s = s.replace('\\times', '*').replace('\\cdot', '*').replace('\\div', '/')
    s = s.replace('×', '*').replace('÷', '/').replace('−', '-').replace('–', '-')
    for _ in range(4):
        s2 = re.sub(r'\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}', r'(\1)/(\2)', s)
        if s2 == s:
            break
        s = s2
    s = re.sub(r'\\text\s*\{[^{}]*\}', ' ', s)
    s = re.sub(r'\\boxed\s*\{([^{}]*)\}', r' \1 ', s)
    s = re.sub(r'\\[a-zA-Z]+', ' ', s)
    return s

def norm_final(s):
    s = latex_clean(s)
    # 关键修复：千分位逗号直接删（不换空格），避免 65,000 拆成 65/000
    s = s.replace('$', ' ').replace('{', ' ').replace('}', ' ')
    s = re.sub(r'(\d),(?=\d{3}\b)', r'\1', s)  # 195,000 -> 195000
    s = re.sub(r'(\d),(?=\d{3}\b)', r'\1', s)  # 再扫一遍 12,0000 类
    s = s.replace(',', '')
    return re.sub(r'\s+', ' ', s).strip()

def gold_final(ans):
    m = re.findall(r'####\s*(-?[\d,]+(?:\.\d+)?)', ans)
    return float(m[-1].replace(',', '')) if m else None

def model_final_v5(text):
    t = norm_final(text)
    for pat in [r'####\s*(-?[\d,]+(?:\.\d+)?)',
                r'\\boxed\s*\{([^}]*)\}',
                r'(?:correct\s+)?answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)',
                r'answer\s+is:?\s*\$?\s*([\d,]+(?:\.\d+)?(?:/[\d,]+)?)']:
        ms = re.findall(pat, t, re.I)
        if ms:
            v = ms[-1].strip()
            if '/' in v:
                return None, 'fraction:' + v
            return float(v.replace(',', '')), 'marked'
    lines = [l for l in t.split('\n') if l.strip()]
    if lines:
        last = lines[-1]
        nums = re.findall(r'\d+(?:\.\d+)?', last)
        if nums and ('=' in last or 'answer' in last.lower()):
            return float(nums[-1]), 'last-line'
    return None, 'none'

chains = {json.loads(l)['qid']: json.loads(l) for l in open(os.path.join(RG, 'p514_chains.jsonl'))}
v4 = {json.loads(l)['qid']: json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl'))}

print('qid | v4旧标签 | 旧mf(method) | v5新mf(method) | gold | 翻转 | 末行原文')
rows = []
for q in sorted(chains):
    c = chains[q]
    gf = gold_final(PURE[q]['answer'])
    mf5, m5 = model_final_v5(c['text'])
    old = v4.get(q, {})
    old_label = old.get('v4_label', '-')
    old_mf = old.get('model_final')
    old_mt = old.get('model_final_method')
    # 新标签
    if mf5 is not None and gf is not None and abs(mf5 - gf) < 1e-6:
        new_label = 'OK'
    elif mf5 is None:
        new_label = 'BAD'
    else:
        new_label = 'BAD'
    flip = '翻转' if old_label != new_label else '—'
    last = [x for x in c['text'].split('\n') if x.strip()][-1]
    rows.append((q, old_label, old_mf, old_mt, mf5, m5, gf, new_label, flip, last))
    print(f"q{q:2d} | {old_label:3s} | {str(old_mf):9s}({str(old_mt):10s}) | "
          f"{str(mf5):9s}({m5:10s}) | {gf} | {flip} | {last[:60]!r}")

print('\n--- 汇总 ---')
print('v5 标签 OK:', [r[0] for r in rows if r[7] == 'OK'])
print('v5 标签 BAD:', [r[0] for r in rows if r[7] == 'BAD'])
print('翻转条数:', sum(1 for r in rows if r[8] == '翻转'))

# BAD 逐条定性：尺子取偏 vs 模型推理错
print('\n--- BAD 定性（对照末行原文与金标）---')
for r in rows:
    if r[7] != 'BAD':
        continue
    q, old_label, old_mf, old_mt, mf5, m5, gf, _, flip, last = r
    # 尺子是否取偏：v5 抠出的数是否与末行自报数一致（末行数字集合含 mf5）
    last_nums = re.findall(r'\d+(?:\.\d+)?', norm_final(last))
    ruler_off = mf5 is not None and str(int(mf5)) not in [str(int(float(x))) for x in last_nums]
    kind = '尺子取偏' if ruler_off else '模型推理错(尺子忠实取数)'
    print(f"q{q}: v5={mf5} gold={gf} method={m5} 旧mf={old_mf}({old_mt}) -> {kind}")
