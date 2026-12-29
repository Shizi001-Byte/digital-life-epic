# C_2573 甲一千二百七十三 · p1005 det_noun 四小桶二级形态归集台账复刻口径独立复核

## 轮次与定位
1078 轮离线复核，纯本地静态。承接 1073 到 1077 轮 answer 侧词法子类台账复核线，本轮复核第六册：p1005 盘的是 p1002 落进 det_noun 八桶里四个小桶（adj_noun、possessive_residue、residual、pron_object）的全部 8 行，在各自 core 上做二级形态归集。复核复刻原始脚本口径，独立重扫 gsm8k_test.jsonl 的 answer，与存量台账逐项对账，确认无数据漂移。台账落盘 p1078_p1005_recheck.json（md5 9a15253e3bee4a8ce86ddaf9b949cef8，7251B，双端一致，不上仓）。

## 复刻口径
数据源 gsm8k_test.jsonl，answer 字段，1319 行。归集链沿用 p1002：answer 按换行与回车拆段；段内含等号才取；取第一个等号右侧；剥残渣；normalize；extract_trailing 判为 bare_num；p997 classify 判为 prep_phrase；p1000 classify_object 判为 det_noun；p1002 classify_det_noun 判入八桶之一。上游 p980 normalize、p994 strip_residue 与 extract_trailing、p997 classify、p1000 classify_object、p1002 classify_det_noun 是口径源头，复核脚本直接 import 复用，不另立；p1005 自己的两份闭集表与 classify_sub2 分类顺序独立落地。

二级归集按下列规则逐槽判定，靠前命中优先：adj_noun 归形容词定语 adj_attrib；possessive_residue 桶内 core 命中系动词标记（be、been、are、is、was、were、am）归所有格黏叙述 possessive_narrative，否则归所有格清洁残留 possessive_clean；residual 桶内 core 命中样本内谓语动词表（took、take、want、wants、wanting、have、has、had、gives、give、sold、sell、bought、buy、rides、rode）归动词叙述小句 residual_verb_narrative，否则归三词形容词加名词复合 residual_adj_compound3；pron_object 桶（core 为空的指示代词宾语）直接归 pron_object。

## 对账结果
全表 n 等于 1319，det_noun 106 行，四小桶归集 8 行。sub_dist 键集合、各计数、most_common 次序；sub2_dist 键集合、各计数、次序；八行样本逐桶的行号、尾巴、core 词序列、二级标签；与 p1002 四桶计数和的对账（8 对 8、count_agree 真）；八条单位测试重算 8/8，全部与存量台账一致，all_match 为真。派生闭合：子类合计等于四桶总行数；对账桶计数与 p1002 存量一致；抽样条数不超过总行数。人工逐条过完 8 行，按规则集独立判定子类，与台账逐条对得上，防空转假通过。

分布：adj_noun 3、possessive_residue 2、residual 2、pron_object 1。二级六类：adj_attrib 3、possessive_clean 1、possessive_narrative 1、residual_verb_narrative 1、residual_adj_compound3 1、pron_object 1。

八行明细：row14 entire students 形容词定语；row298 overall cost 形容词定语；row958 actual number 形容词定语；row9 week s work 所有格清洁残留；row1107 school s population are girls 所有格黏叙述；row153 racoon took some 动词叙述小句；row993 total daily flights 三词复合兜底；row1272 core 为空 指示代词宾语。

## 关键发现
第一，台账存量无数据漂移。复刻同一归集链重扫，命中行、子类、抽样行与原文逐项对得上，p1005 普查结论可作为后续复核的可靠基准。

第二，四个小桶是 det_noun 八桶里剥掉大桶后的剩余成分。大桶是 unit_time、bare_noun、noun_postmod、compound_noun；剩下这 8 行成分最杂：有静态形容词加名词，有撇号 s 被分词切成独立残留的所有格，有被兜底漏判的三词复合，有粘着谓语动词的叙述小句，还有被当限定词剥掉后 core 为空的指示代词宾语。二级归集只在字符与词序列层把能分的分开。

第三，系动词与动词两张表都是样本内已见闭集，不是生产词表。所有格是否黏叙述，靠 core 里有没有系动词线索；residual 是否叙述小句，靠 core 里有没有谓语动词线索。表外的动词形态、表外的系动词不会被命中，这是口径边界，不是识别失败。

第四，pron_object 是异槽误归。that、this 这类指示代词作介词宾语，被上一层当限定词剥掉后 core 为空，才落进这个桶；代词身份与独立代词宾语的边界，留上层词性标注。

第五，兜底不等于认账。residual 桶里混着动词叙述小句和三词复合两种形态，字符层只能靠有没有动词线索粗分；真正的句子成分切分、复合词主从、定语词性身份，都要上层语义与词性判据。本表标签与候选名只落台账，不写进生产词表。

## 边界存疑
- 形容词与名词定语边界、颜色词与分词定语，样本内未出现，真假形容词留上层词性判据。
- 撇号 s 的剥离与派生 s 非变量判定，待正则层与上层复核。
- 叙述小句前缀边界、谓语动词过去式与原形识别，留上层词性标注。
- 三词复合主从、多词定语身份，留上层语义判据。
- 指示代词宾语与独立代词宾语的边界，留上层标注。
- 两张闭集表只覆盖样本内已见词例，上生产前须在更大样本复核零负向迁移。

## 口径瑕疵与待办
- p1005 是 answer 侧十册词法子类台账第六册（p1000、p1001、p1002、p1003、p1004、p1005 已收口），p1006 到 p1009 同路线待逐册复核。
- 阶段判断：样本内离线复核，不构成 B 命题新的救回或误伤证据，不解锁 300 样本扩样。纪律不变：GSM8K 分步标注未核清，不开跑 300。
