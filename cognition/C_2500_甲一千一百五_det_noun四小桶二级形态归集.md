# C_2500 甲一千一百五 · det_noun 四小桶二级形态归集

## 轮次与定位
1005 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 106 条分八桶；1003 钻 noun_postmod、1004 钻 compound_noun。本轮补正交一层，把尚未归集的四个小桶——adj_noun、possessive_residue、residual、pron_object——全表共 8 条逐条二级定性；bare_noun 31 条留下一轮。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object、1002 classify_det_noun。
- 范围：1002 四小桶全表样本，本轮逐条归类。core 为剥掉限定词层后的词序列。
- 二级判定：静态程度或性质形容词定语归 adj_attrib；所有格残留里尾部含系动词标记归 possessive_narrative，否则 possessive_clean；residual 内出现谓语动词归 residual_verb_narrative，否则归 residual_adj_compound3；core 为空归 pron_object。
- 关键边界：谓语动词识别、形容词与名词定语边界、三词复合主从、所有格切分，都留上层词性或词表判据；本轮标签与候选词表只落台账，不写进生产词表。

## 全表归集结果（gsm8k 1319 题）
- 归集面 8 条，与 1002 四小桶条数（3+2+2+1）完全对齐，对账 count_agree=True。
- 二级分布：adj_attrib 3；possessive_clean 1；possessive_narrative 1；residual_verb_narrative 1；residual_adj_compound3 1；pron_object 1；兜底 residual_other 为空。

### 各类型说明
- adj_attrib 3：静态程度或性质形容词加中心名词（entire students / overall cost / actual number）。样本内未出现颜色词与分词定语；真假形容词留上层词性判据。
- possessive_clean 1：所有格标记被分词切成独立 s，尾部无叙述（this week 修饰 work）。撇号 s 剥离与派生 s 非变量判定，待正则层或上层复核。
- possessive_narrative 1：所有格名词后黏系动词加表语叙述（the school 修饰 population，后接 are girls）；叙述小句前缀边界待扩样定性。
- residual_verb_narrative 1：名词加谓语动词加限定词的叙述小句（the racoon took some），不是名词短语；动词过去式或原形识别与小句切分留上层词性标注。
- residual_adj_compound3 1：三词形容词加名词定语加中心名词（total daily flights），被 1002 兜底漏判；多词复合主从与定语词性边界留上层。
- pron_object 1：指示代词 that 作介词宾语，被 1000 当限定词剥掉后 core 为空；代词身份与独立代词宾语边界留上层。

## 关键结论
1. 四小桶内部并不同质：adj_noun 三条都是静态形容词定语；所有格残留要分清清洁收尾与尾部黏叙述两种；residual 兜底里其实混了叙述小句与三词复合两种完全不同的结构；代词宾语自成一类。
2. residual 名义上是兜底筐，本轮两条样本里一条是动词叙述小句、一条是被漏判的三词名词短语。兜底桶不能当作同质集合使用，内部形态差异要继续拆开看。
3. 字符层能初分的只有静态形容词候选、系动词标记与已知动词词表；谓语动词识别、形容词与名词定语边界、三词复合主从，字符正则层继续硬切没有安全增益。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选词表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1005_small_buckets_scan.json，5708B，md5 fe0cbfecb111e385c6692c40b5f6202f，双端一致。
- 与 1002 四小桶条数 8 对账一致；单元测试 8/8 通过。
- 脚本 p1005_small_buckets_scan.py，本地未上仓；复用 1002 原型函数，未改生产脚本。

## 待扩样
- 形容词与名词定语边界、颜色词与材料或气味定语同形混杂，待上层词性标注。
- 所有格撇号 s 剥离、派生 s 非变量判定，待正则层或上层复核。
- 谓语动词过去式与原形识别、叙述小句前缀边界，待上层词性标注与扩样回归。
- 三词及以上复合名词主从、定语词性身份，待上层语义判据。
- 指示代词与独立代词宾语归属、residual 桶内动词叙述与三词名词短语扩样定性。
- 本轮候选句法标签上生产前，待更大样本复核兜底回退零负向迁移。
