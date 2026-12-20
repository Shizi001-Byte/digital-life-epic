# C_2358 甲六百零八 · model_final 通道归属静态对账 · 20 道实测通道与落盘 method 全一致 · q6 收口为 answer-is 跨通道兜底

## 一、起因

862 轮挂起一项：「q6 最终接住路径（boxed 壳拆后由哪条通道取到 12）待上游源码分支复核」。本轮在纯本地、纯正则、不加载模型、不花 API 的前提下，复刻上游 `p762_collect_v4.py` 的 `latex_clean` / `norm_final` / `model_final` 四分支判定，对 20 道 v4 旧链逐道追踪：值到底从哪一条通道被取到，并与落盘的 `model_final_method` 对账。顺带把 856（命中类型）、857（回退分层）、858（候选序列）、859（fraction 归属）在通道层一次性静态复核收口。

## 二、方法

- 输入：`p514_chains.jsonl`（v4 旧链 text）、`p762_value_points.jsonl`（落盘 mf/method/gold）。
- 复刻源码：`latex_clean` 八步（times/cdiv/div 转符号 → frac 四轮 → text → boxed 拆壳 → `\$`/`\%` → 围栏括号 → 其余 LaTeX 命令）；`norm_final`（clean 后剥 `$` `{` `}` `,`，`\s+` 折叠）；`model_final` 四分支顺序：#### → cleaned boxed → correct answer is / answer is → 重复 answer is；未中则 last-line（末行含数字且 `=` 或 `answer`），再退 last-rhs，最后 none。
- 判定全部代码侧：正则只抓宽松数字串，命中位置枚举、通道归属、fraction 判定在代码里做（规避 MCP 正则规范化）。
- 脚本：`tools/p863_channel_trace.py`；读数：`p863_channel_trace.json`。

## 三、读数

### 3.1 通道实测 vs 落盘 method 对账

20/20 一致，零 mismatch。落盘 method 标签忠实于源码分支规则。

| 通道 | 道数 | qid |
|---|---|---|
| answer 通道（marked） | 13 | 1,3,4,5,6,7,9,10,12,13,14,16,17 |
| answer 通道（fraction 子标签） | 1 | 11 |
| last-line 兜底 | 6 | 0,2,8,15,18,19 |
| #### 通道 | 0 | — |
| cleaned boxed 通道 | 0 | — |

### 3.2 answer 通道候选序列（沿用 858 口径）

本轮宽松串枚举只作通道归属佐证，不重复计次；候选数值序列分层沿用 858：marked 13 道 single 6（q1,5,6,9,12,13）/ all_same 7（q3,4,7,10,14,16,17）；q11 为 fraction 子标签单列。q16 退化复读 43 次（上游正则捕获组序列口径，774 挂起）；本轮宽松串在退化复读片段上枚举成上百个候选，属探针噪声，不采用。

### 3.3 q6 接住路径收口（862 挂起项）

- 原文末段：`Carlos will start earning money after 12 years. So, the answer is:` 换行 `\[\boxed{12}\] years.`
- `latex_clean` 第 boxed 步把 `\boxed{12}` 替换成裸 ` 12 `；其后 `norm_final` 又把 `{` `}` 换成空格。boxed 正则在 cleaned 文本上永不命中（PIT-1866② 补强：源码层结构性空跑）。
- 实际接住通道：第 3 条 `answer is` 正则，命中原文 "So, the answer is:"，捕获 12。
- 结论：q6 不是「boxed 通道取到值」，而是「boxed 壳剥离后，同句 answer-is 通道兜底取到值」；head 前句 "after 12 years" 的复述值与答案值同值（862 已记复述在 head）。

### 3.4 阻断与分数个案复核

- q19：`The correct answer is (b) $1596.`，`(b)` 夹在 `answer is` 与 `$1596` 之间，正则要求 is 后直接美元号/数字，被选项字母阻断，未命中 answer 通道，回退 last-line，末行取对 1596（与 857 phrase_blocked 一致）。
- q11：`The answer is: $155/18$`，answer 通道捕获 `155/18`，值含 `/`，按源码判 fraction，`return None, 'fraction:155/18'`（与 859 fraction 归属一致）。
- q0：末行等式叙述 `$195,000 - $130,000 = $65,000 profit`，无 answer 词、含 `=`，触发 last-line；落盘 mf=0.0 是千分位裂段清洗缺陷（PIT-1864），不是通道层脱节——通道归属与落盘一致。

### 3.5 两条零命中通道

- #### 通道：模型链正文 0 命中；`####` 只出现在金标 answer 尾部，模型自生成链不带这个标记。
- cleaned boxed 通道：0 命中；成因是 latex_clean 先拆壳、norm_final 再剥花括号，boxed 正则在 cleaned 文本上不存在可匹配的壳。

## 四、判读

1. **通道层与取值层分开记账**：本轮对账只证明「落盘 method 标签忠实于源码分支规则」；取值层的缺陷（多操作数截断假阳性 PIT-1861、围栏漏采 PIT-1862、抽取/链内归因 PIT-1863、双清洗缺陷 PIT-1864、条件放大 PIT-1865、覆盖缺口 PIT-1866）另册记，不混进通道层一致性。复算一致只证规则忠实，不证规则提取正确（PIT-1836 口径延续）。
2. **boxed 来源丢失是采集顺序问题**：上游在 `latex_clean` 之后才跑 boxed 正则，壳已拆；重建采集脚本若想保留「boxed 来源」这层信息，须在清洗之前先抽 boxed 壳内容，不能在 cleaned 文本上找。
3. **answer-is 是模型链主通道**：14/20 道从 answer-is 取值，last-line 兜底 6/20；模型链正文没有 #### 标记，boxed 壳在清洗后消失。

## 五、边界与挂起

- n=20，v4 旧链写法偏好固定；v3 重生成正文未回存，另一载体通道归属不可回放。
- #### / boxed 零命中是本样本观测，不外推到其他题型或模型版本。
- q16 43 次退化复读整句过滤延续 774 挂起；q6 boxed 原始文本保留层待重建采集脚本时定；两载体 q14/q19 分叉待 v3 正文回存后复跑双侧对账。
- 历史 p514/p761/p762 不重跑；退路触发条件（定位精确率 ≤0.2 / 位互信息 <0.05bit / 6 位结构无效）未满足，不提前转注意力流分支；300 样本不开跑。

## 六、凭证

- 脚本：`tools/p863_channel_trace.py`（py_compile 通过）；读数：`p863_channel_trace.json`。
- 上游源码：`p762/p762_collect_v4.py` 第 27–49 行（正则与 clean）、第 55–73 行（model_final 四分支）。
