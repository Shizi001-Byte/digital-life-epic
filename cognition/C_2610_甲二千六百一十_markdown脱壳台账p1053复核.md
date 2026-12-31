# C_2610 甲二千六百一十 · markdown 脱壳台账 p1053 复核

## 一轮结论
样本层第六册 p1053（md_shell，结构化行 markdown 脱壳最小原型）独立复核闭环。20 案 qid 0–19 完整，71 项 checks 全过，主异常 0，解析失败 0。复核脚本自包含复刻五桶，不 import 台账自身，只回源 p1052、p931、p514。

## 台账对象
原型目标：编号标题、bullet、加粗标签、加粗星号、LaTeX 围栏、boxed 等 markdown 壳层的脱壳口径摸排；与 p1052 复述句剥离正交，核对脱壳后步值序列与 p1052 是否一致、有无新增误伤。

行内键：cls、tags、orig、shell_clean、kept、step_val。行角色走 cls（plain / struct_title / bullet），形态标记走 tags（latex / numbered_title / bullet / bold_label），两套槽位交叉不混。

## 复核得到的口径
1. 壳行归集：struct_title_qids 取含 cls=struct_title 的题，bullet_qids 取含 cls=bullet 的题；本批均为 q19。
2. 步值重算：shell_step_vals = 行内非空 step_val 按行序收集；strip52_step_vals 与 p1052 同题 step_vals 逐项序列相等。
3. 对齐判定：step_vals_match_52 为布尔，等于 shell_step_vals 与 strip52_step_vals 序列是否相等；本批 20/20 对齐，diff 名单为空，两者互补并集覆盖 20。
4. 残留口径：residual 条目 line 字段存的是脱壳后 shell_clean，不是原始 orig；反斜杠与 frac 残留判定以脱壳后 clean 为准。本批 backslash 与 frac_unresolved 指向同一行 q6。
5. 回源对位：gold_final 对 p931 全相等；orig 折叠空白后在 p514 整条 text 折叠串内包含对位。

## 关键观察
- 脱壳层与复述剥离层正交：剥掉 markdown 壳之后，抽出来的步值序列与 p1052 剥离结果完全一致，没有因为脱壳新增误删或误抽。这说明壳层清洗在本批样本上是干净的前置工序，问题不在壳层。
- 唯一残留是 q6 的 frac 骨架：脱壳后 clean 里仍留 frac 分数骨架字样（分子 90、分母 7.5/year），frac 不硬求值、不硬折小数，留上层语义标注处理。
- 壳行本身（编号标题、bullet 引导句）step_val 为空，属于结构占位，不计步；这与 p1052 的 drop 行、p1051 的 struct 行是同一类结构噪声。

## 对后续的指导
- 复核壳层台账时，残留名单的文本基准是 clean 不是 orig，避免把口径记反造成假异常。
- 剩余缺口仍在上层：frac 求值、单位词、跨段右值配对、词性归属，正则壳层不再承担。
- 纪律不变：分步标注可靠性未核清前，不开跑 300 样本。
