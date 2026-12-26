# C_2498 甲一千一百三 · noun_postmod 后置修饰短语句法类型归集

## 轮次与定位
1003 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 桶内实体名词加后置介词短语、定语从句、并列黏连的一类归为 noun_postmod，共 21 条，只到形态层，桶内混杂定语从句、并列、per 比率后缀、时段后缀 PP、普通后置 PP、量词或属格嵌套 PP、不定式小句、谓语叙述小句。本轮补正交一层：对这 21 条的 core 词序列按句法类型二级归集。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object、1002 classify_det_noun。
- 范围：1002 noun_postmod 桶 21 条，本轮逐条归类。core 为剥掉限定词层后的中心词序列。
- 判定顺序：谓语叙述小句、并列黏连、per 比率后缀、det_lead 时段词加后置 PP、定语从句、不定式小句、of 量词或属格嵌套 PP、普通后置 PP、兜底。
- 关键边界：关系从句只认主格 he/she；所有格 his/her/its 出现在 PP 内不算关系从句。时段词落在 core[0]，不在 head。只做字符或词级候选分组，不写进生产词表。

## 全表归集结果（gsm8k 1319 题）
- 归集面 21 条，与 1002 noun_postmod 条数完全对齐，对账 count_agree=True。
- 槽分布：prep 17 / det_lead 4。
- 八桶分布：time_pp 4 / PP_postmod 4 / relclause 3 / PP_nest 3 / per_unit_postmod 3 / inf_clause 2 / coord 1 / narrative_clause 1，合计 21；兜底 residual_postmod 为空。

### 各句法类型说明
- time_pp 4：det_lead 时段词（day/year/hour 等）加后置 PP 或补语（a day from patient visits / a year for miles driven / a year as a bonus to his driver / an hour from working）。时段词在 core[0]，与 1002 unit_time 同属时段族，后置成分剥离边界留上层。
- PP_postmod 4：实体加单个普通后置介词短语（flash sale on Monday / students at that level / trousers from his savings / sisters for helping her）。介词宾语真假实体或量纲身份留上层标注。
- relclause 3：实体加主格关系小句（glasses he wants to buy / crayons she wants / blueberries he picked）。主格 he/she 是字符层可初分线索；所有格 his/her/its 出现在 PP 内不算关系从句。
- PP_nest 3：实体加 of 量词或属格嵌套（skein of yarn / sale of his corn / other half of the year）。of 后宾语与中心词主从、量词结构剥离留上层语义判据。
- per_unit_postmod 3：实体加 per 比率或时段后缀（pound per week / dog per month / dog per year）。per 是稳定字符层线索；比率单位身份另见 1000 per_unit 槽。
- inf_clause 2：实体加不定式小句或固定短语（already stamped pile to begin with / twenties to pay for the lunch）。to 是不定式标记还是介词须上层区分，样本内归不定式。
- coord 1：and 并列黏连多个实体名词（transfer, brokerage, and loan fees）。并列项主从与并列项身份留上层。
- narrative_clause 1：谓语叙述小句黏连（plants are flowering plants）。be 动词在 core 中段为线索，属叙述前缀或小句混入，与围栏等式层无关，留上层剥离。

## 关键结论
1. noun_postmod 名义上都是实体拖后置修饰，剥开后八类句法身份：时段后缀与普通后置 PP 各 4 条并列最多，关系从句、of 嵌套、per 后缀各 3 条，不定式 2 条，并列与叙述小句各 1 条；没有一类占绝对多数。
2. 字符层真正稳的线索只有三条：per 引出比率后缀、be 动词在中段判叙述小句、and 判并列；关系从句靠主格 he/she，但所有格 his/her/its 必须排除，否则会把属格 PP 误判成从句。
3. 时段后缀 PP、of 量词嵌套、不定式 to、实体与后置修饰的切分边界，都是上层词性或语义问题；字符正则在这一桶继续改口径没有安全增益。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选词表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1003_noun_postmod_subkind_scan.json，9996B，md5 17d6721198428d0e7ea906ed227d434b，双端一致。
- 与 1002 noun_postmod 条数 21 对账一致；单元测试 13/13 通过。
- 脚本 p1003_noun_postmod_subkind_scan.py，本地未上仓；复用 980/994/997/1000/1002 原型函数，未改生产脚本。

## 待扩样
- 关系从句主语识别、主格与所有格代词区分，待上层词性标注。
- 不定式标记 to 与介词 to 的区分、of 量词结构与属格嵌套切分，待上层语义判据。
- 实体与后置修饰边界、介词宾语真假量纲身份，待上层词表或标注。
- 时段后缀 PP 的后置成分剥离、并列项主从、叙述小句前缀边界，待扩样定性。
- 本轮候选句法标签上生产前，待更大样本复核兜底回退零负向迁移。
