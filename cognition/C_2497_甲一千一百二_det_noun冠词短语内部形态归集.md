# C_2497 甲一千一百二 · det_noun 冠词短语内部形态归集

## 轮次与定位
1002 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1000 把介词槽内首词落限定词的宾语归为 det_noun，共 106 条，是 prep_phrase 档里数量最大的一桶。本轮补正交一层：剥掉限定词层后看中心名词短语（core）词序列，把这 106 条再按内部形态二级归集。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object。
- 范围：1000 det_noun 桶 106 条，本轮逐条三级归类。prep 槽 obj 首词是限定词，先剥；det_lead 槽 head 已是限定词，直接取 obj 为 core。
- 判定顺序：所有格残留、实体加后置修饰黏连、时段单位短语、形容词加名词、复合名词、裸名词、指示代词宾语、兜底。
- 边界：只做词级形态候选分组，不写进生产词表；形容词与名词定语边界、复合名词主从、后置修饰是否剥离、所有格切分，留上层语义或词性判据。

## 全表归集结果（gsm8k 1319 题）
- 归集面 106 条，与 1000 det_noun 条数完全对齐，对账 count_agree=True。
- 槽分布：prep 73 / det_lead 33。
- 八桶分布：unit_time 33 / bare_noun 31 / noun_postmod 21 / compound_noun 13 / adj_noun 3 / possessive_residue 2 / residual 2 / pron_object 1，合计 106。

### 各形态说明
- unit_time 33：时段单位短语（a 或 an 加 year/week/month/hour/day/night），是时段或比率宾语而非实体量纲；per 引出的比率单位另见 1000 per_unit 槽，不在本桶。
- bare_noun 31：限定词后单个裸名词实体（glasses/pens/salary/food/printer/share 等），实体量纲身份仍待上层标注。
- noun_postmod 21：实体名词加后置介词短语、定语从句或并列黏连（glasses he wants to buy / students at that level / skein of yarn / dog per month 等）。实体与后续修饰的切分边界留上层。
- compound_noun 13：两词名词定语加名词（school supplies / piggy bank / transfer fees / newspaper ads / delivery man / place settings 等）。中心词主从与定语词性边界留上层。
- adj_noun 3：形容词（程度或性质或分词）加名词（entire students / overall cost / actual number）。颜色词与材料、气味定语同形混杂，真假形容词留上层词性判据。
- possessive_residue 2：所有格 s 被分词切成独立 s 残留（week 的 work / school 的 population）。撇号 s 的剥离与派生 s 非变量判定待正则层或上层复核。
- residual 2：多词且未命中上述形态的兜底桶，一条是动词谓语叙述黏连（racoon took some），一条是三词名词短语（total daily flights）；成分待扩样与上层语义定性。
- pron_object 1：指示代词 that 作介词宾语，被 1000 当限定词剥掉后 core 为空；代词身份与独立代词宾语边界留上层。

## 关键结论
1. det_noun 看似是同一堆冠词加名词，剥开后分八种身份：时段单位短语占近三分之一（33/106），裸名词约三成（31/106），后置黏连与复合名词各占两成左右；真正干净的实体裸名词并不占多数。
2. 时段单位是字符层较稳可初分的线索：core 首词落在 year/week/month/hour/day/night 封闭集合即可命中；形容词与名词定语、气味材料定语同形，不能在清洗层硬判。
3. 复合名词主从、后置修饰切分、所有格 s 残留、指示代词宾语归属，都是上层语义问题；字符正则继续在这一桶改口径没有安全增益。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选词表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1002_det_noun_subkind_scan.json，9062B，md5 f1602ca53858dc7761b1daf02b800847，双端一致。
- 与 1000 det_noun 条数 106 对账一致；单元测试 13/13 通过。
- 脚本 p1002_det_noun_subkind_scan.py，本地未上仓；复用 980/994/997/1000 原型函数，未改生产脚本。

## 待扩样
- 形容词与名词定语、颜色词与材料气味定语的边界，待上层词性标注。
- 复合名词定语与中心词主从、实体后置修饰是否剥离，待上层语义判据。
- 所有格撇号 s 剥离与派生 s 非变量判定，待正则层或上层复核。
- 指示代词与独立代词宾语归属、residual 桶内动词叙述与三词名词短语，待扩样定性。
- 时段单位词表（year/week/month/hour/day/night）上生产前，待更大样本复核兜底回退零负向迁移。
