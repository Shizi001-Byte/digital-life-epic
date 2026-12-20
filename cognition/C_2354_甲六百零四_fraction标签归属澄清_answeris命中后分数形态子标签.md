# C_2354 甲六百零四 · marked 捕获值包装形态回放：fraction 标签是 answer-is 命中后的形态子标签，不是第四种兜底路径

## 一、起因
856 分层了 marked 路径 13 道各被哪一类上游正则命中（全走 answer_is）；858 枚举了 answer is 全部位置的候选数值序列。但有一个 method 标签口径一直没核清：q11 的落盘 method 记成 `fraction:155/18`，看起来像独立于 marked / last-line / last-rhs / none 之外的第四种兜底路径。本轮复刻上游 marked 命中通道，把每道的捕获值原样抽出，按 plain / fraction / no_capture 分层，回看 raw 末段包装痕迹（$、%、\boxed、代码块围栏），澄清这个标签到底从哪个分支打出来，并对账捕获值与落盘 mf。

## 二、方法
- 输入：p514_chains.jsonl（v4 旧链 text）、p762_value_points.jsonl（mf/method/gold/v4_label 落盘值），按 qid 对齐。
- 复刻采集脚本 `latex_clean` → `norm_final` 顺序；命中归属按上游顺序复刻：`####` → `boxed` → `answer is`。boxed 壳在 latex_clean 阶段先被拆（856 空跑），本轮只记 raw 痕迹；`####` 与 answer is 位置枚举、捕获串抽取放代码侧。
- 包装形态判定放代码侧：捕获值含 `/` 记 fraction（解析 None）；可剥逗号转 float 记 plain；无捕获记 no_capture。阻断判定复刻 857：answer is 后片段以 `(x)` 选项字母括号开头，判 phrase_blocked，不计 answer_is 命中。正则只抓宽松串 NUM，不写可选分组嵌套（PIT-1852）。
- 包装痕迹另列：扫 raw 链末 160 字符是否含 `\boxed`、`$`、`%`、代码块围栏；痕迹列只作现象记录，不参与命中判定。
- 对账口径：plain / fraction 路径核对捕获末值解析值=落盘 mf；no_capture 路径 mf 来自 last-line 兜底，不在本轮捕获对账范围。
- 纯本地静态，不加载模型，不花 API。脚本 `tools/p859_marked_capture_form.py`，读数 `p859_marked_capture_form.json`。

## 三、读数

### 1. 捕获形态分层（20 道）
| 捕获形态 | 道数 | qid | 说明 |
|---|---|---|---|
| plain（裸数） | 13 | 1,3,4,5,6,7,9,10,12,13,14,16,17 | answer-is 通道捕获裸整数/小数，解析=落盘 mf 13/13 |
| fraction（含斜杠） | 1 | 11 | answer-is 捕获 `155/18`，解析 None，落盘 mf=None |
| no_capture（无 marked 命中） | 6 | 0,2,8,15,18,19 | 走 last-line 兜底，mf 不在本轮对账；其中 q19 为 phrase_blocked，其余 5 道 no_mark |

### 2. 命中通道
- `answer_is`：14 道（13 plain + q11 fraction）；`none`：5 道（q0/q2/q8/q15/q18，no_mark 叙述句）；`phrase_blocked`：1 道（q19，`(b)` 选项字母阻断，857 已核）；`####` 0、cleaned 文本上 `\boxed` 壳正则 0（延续 856 / PIT-1866②）。

### 3. fraction 标签归属对账
- 落盘 method 标 `fraction:xxx` 的样本：**[11]**；捕获值含斜杠的样本：**[11]**；两者集合一致（label_capture_consistent=true）。
- 对照上游 `model_final` 源码：四个 marked 正则 findall 命中后，若捕获值含 `/` 即 `return None, 'fraction:' + v`；否则 `return float(...), 'marked'`。即 `fraction:155/18` 是 **answer-is 通道命中之后、捕获值为分数形态** 的子标签，命中通道仍是 answer-is，不是独立兜底路径。

### 4. 捕获值 = 落盘 mf 对账
- plain 13 道：解析值=落盘 mf **13/13**；fraction q11：落盘 mf=None 一致；捕获层脱节 **0**（mf_mismatch 空）。
- no_capture 6 道的 mf（q0 0.0 / q2 100.0 / q8 230.0 / q15 5.0 / q18 800.0 / q19 1596.0）来自 last-line 兜底，855 / 857 已核，本轮不重复。

### 5. 包装痕迹（raw 末段，现象列）
| qid | 痕迹 | 说明 |
|---|---|---|
| 6 | `\boxed` + `$` | raw `\[\boxed{12}\]`，壳在 cleaned 被拆，boxed 正则空跑，实际靠 answer-is 接住 12 |
| 7 | `%` + `$` | 末段两次 answer is：`60%` 与 `$60$`，`%` 与 `$` 都不进捕获组，捕获均裸 60 |
| 11 | `$` + 代码块围栏 | 末段代码块围栏后 `The answer is: $155/18$`，捕获分数后解析 None |
| 12/13 marked | `$` 包装 | 多数 marked 末段带 `$`，$ 在捕获组外被剥，捕获裸数 |
| 0 | `$` + `%` | no_mark 叙述句（857 已核），走 last-line |

### 6. 两载体对账
- p761（v3）与 p762（v4）method/mf 分叉 4 道：q14（v3 0.0/last-line ↔ v4 2.0/marked）、q16（20.0/last-line ↔ 20.0/marked，值同方法标签互换）、q18（800.0/marked ↔ 800.0/last-line，值同方法标签互换）、q19（v3 15.0/marked ↔ v4 1596.0/last-line）。这是 844 已定位的两载体取值路径分叉，延续挂起待 v3 正文回存复核。

## 四、判读
1. **口径澄清：fraction 不是第四种 method 路径**。它和 marked 同属 answer-is 命中通道，只是捕获值含 `/` 时被上游标成 `fraction:xxx`、解析记 None。后续路径对账（844 path_counter 等）不应把 fraction 单列为一条兜底通道。
2. **捕获层无新脱节**：13 plain 捕获解析=落盘 mf 全一致；q11 分数落盘 None 一致。本轮未在捕获层暴露假阳性或漏接。
3. **包装符号（$ / % / boxed 壳）都在正则捕获组外被剥**：这是上游既有设计，`$`、`%` 不进捕获组，boxed 壳在 latex_clean 阶段先被拆。现状下捕获裸数与落盘一致；若重建采集脚本在原始文本跑，包装保留与剥除要单独一层处理。
4. **q6 boxed 壳正则 cleaned 空跑延续**（PIT-1866②）；q7 百分号包装被正则绕过捕获裸 60，数值对得上，但双端百分号尺子配对仍是挂起项。
5. 本轮未暴露新缺陷机制，**不新增 PIT**；读数并入 marked 路径既有台账。

## 五、边界与挂起
- n=20、v4 旧链写法固定；v3 正文未回存，另一载体捕获值形态不可回放，只对账了 method/mf 字段。
- 分数 / 百分号 / 单位算式未纳入数值解析；q11 分数形态双端尺子补提取延续挂起。
- 代码块围栏样本（q11）单列规则尚未进采集脚本（776 挂起延续）。
- 两载体 4 道分叉待 v3 正文回存 + 第二权重对照；历史 p514/p761/p762 不重跑。
- 重建采集脚本修复方向（原始文本保留包装、boxed 清洗前匹配、选项字母可选间隔等）延续既有挂起项。
