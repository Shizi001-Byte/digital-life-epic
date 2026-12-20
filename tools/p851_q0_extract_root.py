# p851 q0 last-line 抽取脱节根因复现（纯本地静态，不加载模型）
# 复刻 p762_collect_v4.py 的 norm_final + last-line 兜底分支，逐道打印清洗链中间量。
# 目标：定位 q0 为何 mf=0.0 而 vp 末值=65000.0，核对是否千分位逗号裂段取末段造 0.0。
import os, sys, json, re

RG = "/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning"
sys.path.insert(0, RG)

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

NUMSTR = re.compile(r'\d+')

def last_line_extract(text):
    t = norm_final(text)
    raw_lines = [l for l in t.split('\n') if l.strip()]
    if not raw_lines:
        return dict(ok=False, reason='no_line', n_lines=0)
    last = raw_lines[-1]
    nums = NUMSTR.findall(last)
    has_eq = '=' in last
    has_ans = 'answer' in last.lower()
    if nums and (has_eq or has_ans):
        return dict(ok=True, reason='last-line', n_lines=len(raw_lines), last=last,
                    nums=nums, tail=nums[-1], made=float(nums[-1]))
    return dict(ok=False, reason='cond_miss', n_lines=len(raw_lines), last=last, nums=nums,
                has_eq=has_eq, has_ans=has_ans)

chains = {json.loads(l)['qid']: json.loads(l) for l in
          open(os.path.join(RG, 'p514_chains.jsonl'))}
rows = [json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl'))]

out = []
for r in rows:
    if r['model_final_method'] != 'last-line':
        continue
    qid = r['qid']
    chain = chains.get(qid)
    res = last_line_extract(chain['text']) if chain else dict(ok=False, reason='no_chain')
    vp_last = r['vp'][-1]['value'] if r['vp'] else None
    res['qid'] = qid
    res['mf_落盘'] = r['model_final']
    res['vp末值'] = vp_last
    res['脱节'] = (res.get('made') != vp_last) if (res.get('made') is not None and vp_last is not None) else None
    out.append(res)

for res in out:
    print('q%d  method=last-line  mf落盘=%s  vp末=%s  脱节=%s  清洗后行数=%s' %
          (res['qid'], res['mf_落盘'], res['vp末值'], res['脱节'], res.get('n_lines')))
    if res.get('last'):
        print('  清洗后末行: %s' % res['last'])
        print('  nums片段: %s  末段=%s  造值=%s' % (res.get('nums'), res.get('tail'), res.get('made')))

# q0 逐词裂段证据：原始末行 vs 清洗后末行
q0text = chains[0]['text']
q0 = q0text.split('\n')[-1]
print('\n=== q0 裂段证据 ===')
print('原始 text 行数: %d  清洗后行数: %d' %
      (len([l for l in q0text.split(chr(10)) if l.strip()]),
       len([l for l in norm_final(q0text).split(chr(10)) if l.strip()])))
print('原始末行: %r' % q0)
print('清洗末行: %r' % norm_final(q0))
seg = NUMSTR.findall(norm_final(q0))
print('正则片段: %s  末段=%r -> float=%s' % (seg, seg[-1], float(seg[-1])))

json.dump(out, open(os.path.join(os.path.dirname(__file__), 'p851_q0_extract_root.json'), 'w'),
          ensure_ascii=False, indent=1)
print('\n已写 p851_q0_extract_root.json')
