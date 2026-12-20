# C_2349 甲五百九十九 · marked 末候选位置稳健性核查：13 道全落尾部，歧义皆同值复读/包装

## 一、起因
852/853 已把缺陷定位集中在 `last-line` 兜底分支：norm_final 先整链折叠行界、条件拿整链判断（条件恒真）、千分位逗号先剥后裂段。`marked` 路径（####/boxed/answer is 四个标记正则）的末候选是否也会取到中间量，此前未独立核查。本轮只做这一层：marked 正则在折叠整链上 `findall(...)[-1]` 取末候选，末候选落在哪里、解析值是否与落盘 mf 一致、raw 文本上标记是否多次出现。

## 二、方法
- 输入：p514_chains.jsonl（v4 旧链 text）、p762_value_points.jsonl（mf/method/gf/vp 落盘值）。
- 复刻采集脚本 `latex_clean` / `norm_final` 顺序；四个 marked 正则按 P1 hash → P2 boxed → P3 answer_is → P4 answer_loose 顺序在 cleaned 整链上跑，第一个非空取 `ms[-1]`。
- 记录：命中正则、末候选串、末候选在 cleaned 文本的归一化位置（start/len，≥0.7 记 tail）、候选解析值、raw 文本上 hash/boxed/answer 出现次数、歧义标记（任一标记 ≥2 次）。
- chain_hit 行号/形态直接读落盘 vp，不复刻 CHAIN 围栏正则（PIT-1859/1862）；NUMSTR 只抓宽松串，解析放代码侧（PIT-1852）。
- 纯本地静态，不加载模型，不花 API。脚本 `tools/p854_marked_last_candidate.py`，读数 `p854_marked_last_candidate.json`。

## 三、读数

### 1. marked 13 道总览
| qid | 命中正则 | 候选串 | 归一化位置 | 落尾部 | 歧义 | mf | gf | v4 |
|---|---|---|---|---|---|---|---|---|
| 1 | answer_is | 64 | 0.964 | 是 | 否 | 64 | 64 | OK |
| 3 | answer_is | 460 | 0.956 | 是 | 是 | 460 | 460 | OK |
| 4 | answer_is | 366 | 0.942 | 是 | 是 | 366 | 366 | OK |
| 5 | answer_is | 694 | 0.966 | 是 | 否 | 694 | 694 | OK |
| 6 | answer_is | 12 | 0.963 | 是 | 否 | 12 | 13 | BAD |
| 7 | answer_is | 60 | 0.976 | 是 | 是 | 60 | 60 | OK |
| 9 | answer_is | 57500 | 0.952 | 是 | 否 | 57500 | 57500 | OK |
| 10 | answer_is | 6 | 0.967 | 是 | 是 | 6 | 6 | OK |
| 12 | answer_is | 2 | 0.959 | 是 | 否 | 2 | 2 | OK |
| 13 | answer_is | 80 | 0.974 | 是 | 否 | 80 | 80 | OK |
| 14 | answer_is | 2 | 0.980 | 是 | 是 | 2 | 2 | OK |
| 16 | answer_is | 20 | 0.988 | 是 | 是 | 20 | 20 | OK |
| 17 | answer_is | 104 | 0.978 | 是 | 是 | 104 | 104 | OK |

- 命中正则计数：answer_is 13；hash 0；boxed 0；answer_loose 0。
- 末候选落尾部 13/13（位置 0.942–0.988），中间位置 0。
- 候选解析值 = 落盘 mf：13/13；解析分叉 0。

### 2. 歧义 7 道的上下文
- q3/q4/q10/q14/q17：answer 两次，同值双现（叙述答案句 + 末尾答案句，值相同），`[-1]` 取末值，值一致。
- q7：前句 `The answer is: \(60%\).`，末句 `The answer is: $60`；百分号形态被正则剥成裸数 60，形态包装层（838/840 已记），值一致 OK。
- q16：answer 出现 43 次，整句退化复读堆叠，值全是 20，`[-1]` 取 20 一致；整句过滤是 774 挂起项，本轮只记现象。

### 3. 非 marked 背景行
- last-line 5 道（q0/q2/q8/q15/q18）：raw 无任何 answer/boxed/hash 标记，确属走到兜底分支；缺陷见 PIT-1864/1865。
- q19：raw answer 1 次但 marked 未命中，回退 last-line 取 1596（OK）。原文 `The correct answer is (b) $1596`——选项字母 `(b)` 插在 answer is 与数字之间，P3 正则要求 is 后紧邻可选 `$`，被 `(b)` 阻断。这是 marked 正则覆盖缺口（n=1）。
- q11：fraction:155/18，分数形态分支，mf None（838/846 挂起）。

## 四、判读
1. **marked 路径末候选位置稳健性通过**：现有 13 道末候选全在尾部、解析全对、与落盘 mf 一致；歧义全部来自同值复读/同值双现/百分号包装，零观测取到中间量或中间错值。与 852/853 的结论对照——风险集中在 `last-line` 兜底分支，marked 分支本身的 `[-1]` 取末候选在本样本不构成位置风险。
2. **boxed 正则空跑隐患**：`latex_clean` 先把 `\boxed{...}` 拆成 ` \1 `，P2 boxed 正则在 cleaned 文本上永不命中；本样本 raw 无 boxed（0 道），隐患未暴露，属清洗顺序与正则顺序内部矛盾，重建时注意。
3. **选项字母阻断**：q19 `(b)` 阻断 answer 正则，回退 last-line；兜底取对了值，但 method 标签记成 last-line（844 method 标签抖动延续）。n=1 不升格。
4. q6 BAD（mf12/gf13）：marked 抽取层无误，错在链内算错（850 双层归因已记）。

## 五、边界与挂起
- n=20、v4 旧链写法固定；零观测不升格为「marked 路径永远稳健」。
- v3 正文未回存，另一载体上 marked 命中情况不可观测。
- 历史 p514/p761/p762 不重跑；重建采集脚本时：marked 在原始文本跑（保留包装）、选项字母/括号作为可选间隔、boxed 正则在清洗前匹配、marked 与 last-line 口径对齐（挂起修复方向）。
- q16 退化复读整句过滤、q11 分数形态尺子、q7 百分号双端配对，延续既有挂起项。
