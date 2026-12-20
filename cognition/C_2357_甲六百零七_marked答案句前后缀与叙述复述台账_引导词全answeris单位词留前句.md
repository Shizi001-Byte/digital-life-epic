# C_2357 甲六百零七 · marked 答案句前后缀与叙述复述台账：引导词全 answer-is，单位词留前句，11/13 前句已复述末值

## 一、起因
861 核完 marked 13 道答案句的数值与包装壳分层；本轮补最后一块排版台账——引导词形态、最后一处候选值壳之后的后缀、答案句内前句叙述段是否已复述末值数值。与 858（answer-is 候选序列）、861（包装壳）分工：858 记序列翻转，861 记壳符号，本轮记前后缀位置与复述归属。

## 二、方法
- 输入：p514_chains.jsonl（v4 旧链 text）、p762_value_points.jsonl（mf/method/gold/v4_label/n_vp 落盘值），按 qid 对齐；只取 method 以 `marked` 开头的 13 道。
- 复刻采集脚本 `latex_clean` → `norm_final` 顺序；命中归属沿用 856 结论（13 道全走 answer_is，boxed 壳在 cleaned 上恒不命中，PIT-1866②），本轮不重判归属，只记 raw 排版事实。
- 答案句取最后一个含 `answer is` 的行；`head`=该行最后一个 `answer is` 之前的叙述段，`tail`=之后段。数值与后缀只在 tail 判定，前句数字不混入。
- 宽松串 NUM=`[\d,./-]+`，解析与形态判定放代码侧；不写可选分组嵌套（PIT-1852）。闭合 `$` 是包装壳符号，后缀判定前先剥掉，不计句读/单位词。
- 三层口径：
  - 引导词：含 `correct answer is` 记 correct_answer_is，否则 answer_is（代码侧 lower.find）。
  - 后缀：tail 最后一处候选值壳之后剩余字符，分 none / trailing_period / unit_word / period+unit；无内联值记 no_inline。
  - 前句复述：head 段宽松串解析后存在 == mf（容差 1e-6）记 yes，否则 no；yes 记紧随单位词片段。
- 对账口径：tail 末候选解析=落盘 mf；q6 句内空 match=None 单列，不并入数值对账。
- 纯本地静态，不加载模型，不花 API。脚本 `tools/p862_marked_suffix_narrative.py`，读数 `p862_marked_suffix_narrative.json`。

## 三、读数

### 1. 引导词形态（13 道）
| 形态 | 道数 | qid | 说明 |
|---|---|---|---|
| answer_is | 13 | 1,3,4,5,6,7,9,10,12,13,14,16,17 | 句内均为 `The answer is` / `As deduced, the answer is` |
| correct_answer_is | 0 | — | correct 阻断样本 q19 在兜底 last-line 侧（PIT-1866①），marked 通道无此缺口 |

### 2. 候选值后缀（tail 最后一处壳之后）
| 后缀形态 | 道数 | qid | 说明 |
|---|---|---|---|
| none（壳后空） | 11 | 1,3,4,5,7,9,10,12,13,14,17 | 答案值壳后无句读、无单位词 |
| trailing_period（仅尾点） | 1 | 16 | `: $20$.`，退化复读样本，尾点延续 774 挂起 |
| unit_word / period+unit | 0 | — | tail 候选壳后无单位词后缀 |
| no_inline（句内空） | 1 | 6 | 值落在独立 boxed 行 |

### 3. 前句叙述复述
| 复述 | 道数 | qid | 说明 |
|---|---|---|---|
| yes（head 已含末值数值） | 11 | 1,3,6,7,9,10,12,13,14,16,17 | answer-is 是第二次落点，前句叙述已讲过一遍 |
| no（head 无铺垫值） | 2 | 4,5 | 答案句直出 `The answer is: $<num>$`，无前句叙述 |

- tail 段内候选值重复次数：tailrep=1 十二道，q6=0；**重复全发生在 head 前句，tail 段内不重复**。

### 4. 逐道明细
| qid | mf | gold | v4 | 引导词 | 后缀 | head 复述 | head 紧随单位词 | tailrep |
|---|---|---|---|---|---|---|---|---|
| 1 | 64.0 | 64.0 | OK | answer_is | none | yes | dollars for all the glasses | 1 |
| 3 | 460.0 | 460.0 | OK | answer_is | none | yes | text（LaTeX 命令词，噪声） | 1 |
| 4 | 366.0 | 366.0 | OK | answer_is | none | no | — | 1 |
| 5 | 694.0 | 694.0 | OK | answer_is | none | no | — | 1 |
| 6 | 12.0 | 13.0 | BAD | answer_is | no_inline | yes | years | 0 |
| 7 | 60.0 | 60.0 | OK | answer_is | none | yes | of the entire students enrolled in hip-hop dance | 1 |
| 9 | 57500.0 | 57500.0 | OK | answer_is | none | yes | dollars | 1 |
| 10 | 6.0 | 6.0 | OK | answer_is | none | yes | miles in（head 内 6 出现 5 次） | 1 |
| 12 | 2.0 | 2.0 | OK | answer_is | none | yes | boxes of pizza | 1 |
| 13 | 80.0 | 80.0 | OK | answer_is | none | yes | jelly beans | 1 |
| 14 | 2.0 | 2.0 | OK | answer_is | none | yes | lego sets | 1 |
| 16 | 20.0 | 20.0 | OK | answer_is | trailing_period | yes | The answer is（复读句，噪声） | 1 |
| 17 | 104.0 | 104.0 | OK | answer_is | none | yes | The（下句引导词，噪声） | 1 |

### 5. 新观测
1. **答案值与单位词分离**：tail 候选壳后 0 道单位词后缀，单位词（dollars/years/boxes of pizza/jelly beans/lego sets 等）全留在前句叙述；重建采集脚本时取值正则无需处理 tail 单位词，单位词归属在 head 层。
2. **前句复述是常态（11/13）**：模型在答案句前已把末值讲过一遍，answer-is 通道是第二次落点；858 记的全同值复读，重复位在 head 前句，不在 tail 段内（tailrep=1 十二道）。
3. **两类特殊复述分开记**：q6 是错值自洽复述——前句 `12 years` 与末值 12 一致，gold 13，属链内错值自洽，抽取路径忠实（沿用 PIT-1863：抽取层与链内层分开记）；q16 是退化复读 43 次，延续 774 挂起，整句过滤规则未进采集脚本。
4. **单位词提取噪声**：q3 `\text` 命令词、q16 复读句 `The answer is`、q17 下句 `The` 被紧随单位词正则抓到，仅作现象分层，不升格为可靠单位词台账；可靠单位词见上表非噪声行。
5. **引导词零 correct**：marked 通道 13 道全 `answer is`；选项字母/`correct` 阻断只出现在兜底侧 q19（PIT-1866①），两侧缺口不混记。

## 四、判读
1. marked 答案句排版台账至此补齐：引导词、后缀、复述归属三层落盘；tail 末候选解析与落盘 mf **12/12**，capture_mismatch 空，q6 句内空单列沿用既有 PIT-1866。
2. 单位词留前句、复述在 head、壳后无后缀——三条事实对重建采集脚本的取值层有直接指导：取值只认 tail 壳内数值，单位词不进取值正则。
3. 本轮未暴露新缺陷机制，**不新增 PIT**；读数并入 marked 既有台账。

## 五、边界与挂起
- n=20、v4 旧链写法固定；v3 正文未回存，另一载体前后缀形态不可回放，只对账了 method/mf/n_vp 字段。
- 分数 / 百分号 / 单位算式未纳入数值解析；q11 分数形态、q7 百分号双端尺子补提取延续挂起。
- q6 最终接住路径（boxed 壳拆后由哪条通道取到 12）待上游源码分支复核；本轮只记 raw 事实，不判归属。
- q16 退化复读整句过滤、尾点清洗规则、代码块围栏样本单列规则尚未进采集脚本（774 / 776 / 859 挂起延续）。
- 两载体 4 道分叉待 v3 正文回存 + 第二权重对照；历史 p514/p761/p762 不重跑。
- 退路触发条件（定位精确率 ≤0.2 / 位互信息 <0.05bit / 6 位结构无效）未满足，不提前转注意力流分支；300 样本不开跑。
