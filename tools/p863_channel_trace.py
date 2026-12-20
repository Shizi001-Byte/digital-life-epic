# p863 静态复刻 model_final 四分支通道追踪（纯正则，不加载模型，不花 API）
# 目的：核 862 挂起「q6 boxed 壳拆后由哪条通道接住」；逐道对账落盘 method 与源码分支实测是否一致
# 规避 PIT-1852/859：model_final 四分支识别与 fraction 判定全部代码侧做，宽松串只抓字符类
import os, sys, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, RG)
import q509_pool as QP

NUMSTR = r'[\d,./-]+'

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

def nums_after(seg):
    out = []
    for x in re.findall(NUMSTR, seg):
        if x.strip('.,/-'):  # 剔纯句点/逗号/斜杠/负号噪声项
            out.append(x)
    return out

def _direct_number(seg):
    # 复刻上游：is 后剥空白/冒号/美元号，首字符须是数字或分数斜杠，否则阻断（选项字母/括号占位）
    s = seg.lstrip().lstrip(':').lstrip().lstrip('$')
    return len(s) > 0 and (s[0].isdigit() or s[0] == '/')

def trace_channels(t):
    # 复刻上游分支顺序：hash -> boxed(cleaned) -> answer(correct 变体) -> answer2
    res = {'hash': [], 'boxed': [], 'answer': [], 'answer2': []}
    h = t.find('####')
    if h >= 0:
        res['hash'] = nums_after(t[h+4:])
    b = t.find('\\boxed')
    if b >= 0:
        lb = t.find('{', b)
        rb = t.find('}', lb)
        if lb >= 0 and rb >= 0:
            res['boxed'] = [t[lb+1:rb].strip()]
    low = t.lower()
    starts = []
    idx = low.find('answer is')
    while idx >= 0:
        starts.append(idx)
        idx = low.find('answer is', idx+1)
    for s0 in starts:
        seg = t[s0+9:]
        if _direct_number(seg):  # 阻断判定代码侧：夹 (b) 等占位则不算 answer 命中
            res['answer'].extend(nums_after(seg))
            res['answer2'].extend(nums_after(seg))
    return res

chains = {}
for line in open(os.path.join(RG, 'p514_chains.jsonl')):
    r = json.loads(line)
    chains[r['qid']] = r

p762 = {}
for line in open(os.path.join(RG, 'p762_value_points.jsonl')):
    r = json.loads(line)
    p762[r['qid']] = r

out = []
for qid in sorted(chains):
    text = chains[qid]['text']
    t = norm_final(text)
    trace = trace_channels(t)
    hit = None
    for name in ('hash', 'boxed', 'answer', 'answer2'):
        if trace[name]:
            hit = name
            break
    lines = [l for l in t.split('\n') if l.strip()]
    if hit is None:
        fb = None
        if lines:
            last = lines[-1]
            if nums_after(last) and ('=' in last or 'answer' in last.lower()):
                fb = 'last-line'
        hit = fb if fb else 'last-rhs'
    rec = p762.get(qid, {})
    out.append(dict(qid=qid, chan=hit, trace=trace,
                    disk_mf=rec.get('model_final'), disk_method=rec.get('model_final_method'),
                    gold=rec.get('gold_final')))

for o in out:
    print('q%d chan=%s disk_mf=%s disk_method=%s gold=%s' % (
        o['qid'], o['chan'], o['disk_mf'], o['disk_method'], o['gold']))
    for k, v in o['trace'].items():
        if v:
            print('    %-7s %s' % (k, v))

print('\n=== 通道对账 ===')
mism = []
for o in out:
    dm = o['disk_method']
    if dm == 'marked' and o['chan'] not in ('hash', 'boxed', 'answer', 'answer2'):
        mism.append((o['qid'], dm, o['chan']))
    if dm == 'last-line' and o['chan'] != 'last-line':
        mism.append((o['qid'], dm, o['chan']))
    if isinstance(dm, str) and dm.startswith('fraction') and o['chan'] != 'answer':
        mism.append((o['qid'], dm, o['chan']))
print('mismatch:', mism)
json.dump(out, open(os.path.join(os.path.dirname(__file__), 'p863_channel_trace.json'), 'w'), ensure_ascii=False, indent=1)
