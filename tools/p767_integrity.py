# p767_integrity.py
# 767 轮：v4 旧链 text 自身完整性核查（景华 1875 第三节迁移：先验对方册完整，再验自己重复）。
# 纯静态，不加载模型，不调 API。
# 核查维度：
#   1. 末行闭合：末行结尾是否为标点/单位/括号/数字，而非半截算式；
#   2. 相邻重复行（行间复读）；
#   3. 行内复读（同一句段在一行内出现两次，如 q16/q17）；
#   4. 末值 method 分布；标签与 mf/gold 对照。
# 数据：p514_chains.jsonl（旧链 text）、p762_value_points.jsonl（v4 标签/末值）。
import json, re, os

RG = '/sandboxdata/workspace/file/pure_yin_engine/yin_tai_engine_v1/yin_tai_data/reports/gua_v2_reasoning'
ch = {json.loads(l)['qid']: json.loads(l) for l in open(os.path.join(RG, 'p514_chains.jsonl'))}
v4 = {json.loads(l)['qid']: json.loads(l) for l in open(os.path.join(RG, 'p762_value_points.jsonl'))}

# 末行闭合：结尾字符属于 . ! ? ) ] 】 } 数字 字母 单位 美元符号 百分号
CLOSE = set('.!?)】]}%$0123456789abcdefghijklmnopqrstuvwxyz')
def last_closed(line: str) -> bool:
    s = line.rstrip()
    if not s:
        return False
    return s[-1] in CLOSE

def intra_repeat(line: str) -> bool:
    # 行内复读：去掉 LaTeX 公式与数字后，出现两个相同的句段
    parts = re.split(r'[.:,;]', line)
    parts = [p.strip().lower() for p in parts if len(p.strip()) > 8]
    return len(parts) != len(set(parts))

rows = []
for q in sorted(ch):
    c, v = ch[q], v4.get(q, {})
    text = c['text']
    lines = [x for x in text.split('\n') if x.strip()]
    n_lines = len(lines)
    last = lines[-1] if lines else ''
    closed = last_closed(last)
    adj_dup = [i for i in range(1, n_lines) if lines[i].strip() == lines[i-1].strip()]
    rep_line = [i for i, ln in enumerate(lines) if intra_repeat(ln)]
    rows.append(dict(
        qid=q, n_tok=c['n_tok'], n_lines=n_lines, closed=closed,
        adj_dup=adj_dup, repeat_lines=rep_line,
        v4=v.get('v4_label', '-'), mf=v.get('model_final'),
        gold=v.get('gold_final'), method=v.get('model_final_method'),
        last=last[-40:],
    ))

print('qid n_tok lines closed adj_dup repeat v4  mf  gold  method  last')
for r in rows:
    print(f"q{r['qid']:2d} {r['n_tok']:4d} {r['n_lines']:2d}  closed={int(r['closed'])} "
          f"adj={r['adj_dup']} rep={r['repeat_lines']} {r['v4']:3s} "
          f"{str(r['mf']):9s} {str(r['gold']):9s} {str(r['method']):16s} {r['last']!r}")

# 汇总
bad = [r for r in rows if r['v4'] == 'BAD']
not_closed = [r['qid'] for r in rows if not r['closed']]
print('\n--- 汇总 ---')
print('总链:', len(rows))
print('BAD 链:', [r['qid'] for r in bad])
print('末行未闭合:', not_closed if not_closed else '无')
print('相邻重复行:', {r['qid']: r['adj_dup'] for r in rows if r['adj_dup']} or '无')
print('行内复读行:', {r['qid']: r['repeat_lines'] for r in rows if r['repeat_lines']} or '无')
print('method 分布:', {m: sum(1 for r in rows if r['method'] == m) for m in set(r['method'] for r in rows)})

# BAD 链完整性逐条判读
print('\n--- BAD 链完整性判读 ---')
for r in bad:
    verdict = '完整闭合' if r['closed'] else '末行未闭合(截断嫌疑)'
    print(f"q{r['qid']}: {verdict}; 无相邻重复={not r['adj_dup']}; "
          f"末值 method={r['method']}; mf={r['mf']} gold={r['gold']}")
