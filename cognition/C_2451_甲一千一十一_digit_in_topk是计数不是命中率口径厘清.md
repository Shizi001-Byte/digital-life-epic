# C_2451 甲一千一十一｜digit_in_topk 是计数不是命中率：口径厘清与双指标分报

## 轮次
956 轮，2026-12-24。离线读表，不重载模型、不调云端 API、不派子 Agent。

## 背景
955 轮把 19 题、194 锚点按两类锚点（rhs_end / line_end）分开汇总，其中 digit_in_topk 一栏给出的均值（line_end|punct 0.9208、rhs_end|digit 0.6143 等）被读成数字是否进入 top-k 的命中率。遗留疑点：punct 桶 0.9208 偏高，机理未明。

## 溯源结论
回到采集脚本逐题核对：全 19 题 digit_in_topk 采集侧口径统一为
sum(1 for i, _ in topk if DIGIT_MASK[i])，即 top-50 内数字 token 的个数，取值 0..11。
不存在布尔 0/1 与计数两种写法混写；部分题取值集合只见 0/1，是因为样本里计数没超过 1，不是布尔口径。

## 修正后读数（194 锚点）
按锚点类型：

| 锚点类型 | n | 命中率 hit_rate(count>0 占比) | 平均个数 count_mean | ent 均值 | top1_p 均值 | digit_lp 均值 | top1_is_digit 比例 |
|---|---|---|---|---|---|---|---|
| rhs_end | 71 | 0.2676 | 0.7606 | 0.0793 | 0.9485 | -28.8363 | 0.0563 |
| line_end | 123 | 0.2927 | 0.7642 | 0.4514 | 0.7536 | -22.8181 | 0.0325 |

锚点类型 × piece 桶：

| 格 | n | hit_rate | count_mean |
|---|---|---|---|
| rhs_end|digit | 70 | 0.2571 | 0.6143 |
| line_end|digit | 4 | 0.2500 | 0.2500 |
| line_end|text | 18 | 0.0000 | 0.0000 |
| line_end|punct | 101 | 0.3465 | 0.9208 |
| rhs_end|punct | 1 | 1.0000 | 11.0000 |

## 观察
1. 955 的 0.9208 不是命中率虚高，而是平均个数；折算命中率为 0.3465。punct 片仍有 34.7% 锚点 top-50 挤进至少一个数字 token，高于 text 片的 0%，这一差异留待后续，量纲已对齐。
2. punct 桶计数长尾偏态：101 个锚点多数为 0，少数取 2/4/7 拉高均值，count_mean 受长尾影响；命中率比均值更稳。
3. rhs_end|punct 仅 n=1、count=11，单点不下结论。
4. 再印证 PIT-1766：数字倾向取 digit_lp_mean，不靠 top1 身份；两类 top1_is_digit 比例都极低。

## 口径纪律（进坑库 PIT-1873）
- digit_in_topk 按计数理解；要命中率另算 hit=(dit>0) 占比，两者分报。
- 计数类指标同时给命中率与平均个数，标注长尾偏态，不单看均值。
- 后续采录落盘建议直接存 digit_hit(bool) 与 digit_cnt(int) 两个字段，避免下游再猜。

## 边界
样本 19 题、compute=0，未算 MI/AUROC/McNemar；line_end|digit n=4、rhs_end|punct n=1 样本过小不下该格结论；历史落盘 json 不重跑。台账：p956_unified_dit.json（md5 9099fd39f7d3c6eeb4293c2a500f8e7e）。
