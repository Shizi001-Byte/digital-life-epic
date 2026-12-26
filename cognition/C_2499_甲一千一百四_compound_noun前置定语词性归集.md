# C_2499 甲一千一百四 · compound_noun 前置定语词性二级归集

## 轮次与定位
1004 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 桶内两词 core、前词作定语、后词作中心词的一类归为 compound_noun，共 13 条，只到形态层，桶内混杂普通名词定语、动名词定语、-y 派生形容词定语、词汇复合粘着成分。本轮补正交一层：对这 13 条的前置定语按字符或词级形态二级归集，定语词性与复合边界留上层。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object、1002 classify_det_noun。
- 范围：1002 compound_noun 桶 13 条，本轮逐条归类。core 为剥掉限定词层后的两词序列，core[0] 是前置定语，core[1] 是中心词。
- 判定顺序：core 非两词兜底 residual_compound；core[0] 以 -ing 结尾归 gerund_attrib；其余两词归 noun_attrib 兜底。
- 关键边界：-y 后缀无法区分形容词、名词、粘着成分，不进自动判据；形容词定语与词汇复合粘着成分只作人工对照单列。只做字符或词级候选分组，不写进生产词表。

## 全表归集结果（gsm8k 1319 题）
- 归集面 13 条，与 1002 compound_noun 条数完全对齐，对账 count_agree=True。
- 槽分布：prep 13。
- 自动桶分布：noun_attrib 11 / gerund_attrib 2；兜底 residual_compound 为空。
- 人工对照：adj_like 1 条（fruity scents，-y 派生形容词）；compound_lex 1 条（piggy bank，粘着首词）。两者在自动判据里都落入 noun_attrib，仅人工标注单列。

### 各类型说明
- noun_attrib 11：普通名词作定语加中心名词（school supplies / transfer fees / brokerage fee / newspaper ads / television ads / jogger jeans / delivery man / vanilla scents / place settings，外加人工对照的 fruity scents、piggy bank）。定语名词与中心词主从、用途或来源身份留上层标注。
- gerund_attrib 2：动名词 -ing 作定语加中心名词（shopping trip / gardening store）。-ing 后缀是字符层可初分线索；动名词与分词过去式边界留上层。
- adj_like 人工对照：-y 派生形容词定语（fruity scents）。-y 后缀同时落在名词（delivery man）与粘着成分（piggy bank）上，字符层无法一刀切区分，不进自动判据。
- compound_lex 人工对照：piggy bank 首词 piggy 是粘着或词汇复合成分，不能独立作名词定语；字符层无稳线索，仅人工标注。

## 关键结论
1. compound_noun 名义上都是两词复合，剥开后前置定语词性并不单一：样本内以普通名词定语为主体（11 条），动名词定语 2 条，另有 -y 形容词与粘着复合各 1 条需人工对照。
2. 字符层真正稳的线索只有 -ing 动名词后缀；本轮初版曾把 -y 后缀当作形容词线索，结果误判 delivery（名词）与 piggy（粘着成分）两条，已撤销该自动判据，-y 改为人工对照。
3. 名词定语与形容词定语的区分、复合词主从、粘着语素识别，都是上层词性或词表问题；字符正则在这一桶继续靠后缀硬切没有安全增益。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选词表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1004_compound_noun_attrib_scan.json，6099B，md5 87b9a97793ef8ea4967c40f8c1355a16，双端一致。
- 与 1002 compound_noun 条数 13 对账一致；单元测试 13/13 通过。
- 脚本 p1004_compound_noun_attrib_scan.py，本地未上仓；复用 980/994/997/1000/1002 原型函数，未改生产脚本。

## 待扩样
- 定语是名词还是形容词、复合名词主从关系，待上层词性或词表标注。
- -y 结尾名词（berry/cherry 类）与 -y 形容词反例面，待扩样复核。
- 粘着语素与词汇复合首词识别，待上层词表或形态标注。
- 动名词与现在分词定语边界、用途与来源定语身份，待扩样定性。
- 本轮候选句法标签上生产前，待更大样本复核兜底回退零负向迁移。
