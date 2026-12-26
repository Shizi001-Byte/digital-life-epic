# C_2496 甲一千九十六 · noun_plain 兜底桶内部形态归集

## 轮次与定位
1001 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1000 把介词槽内未命中限定词、代词、数词、形容词、动词领头的宾语兜底为 noun_plain，共 62 条，是 prep_phrase 档里成分最杂的一桶。本轮补正交一层：剥掉首介词后看宾语词序列，把这 62 条再按内部形态二级归集。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object。
- 范围：1000 noun_plain 桶 62 条，本轮逐条三级归类。
- 判定顺序：异体残词、人名接收者、固定成语、量词短语、被动小句、名词化动名词、实体加后置修饰、复合名词、裸名词。
- 边界：只做词级形态候选分组，不写进生产词表；人名专有名词身份、动名词与普通名词边界、后置修饰是否剥离、复合名词主从，留上层语义或词性判据。

## 全表归集结果（gsm8k 1319 题）
- 归集面 62 条，与 1000 noun_plain 条数完全对齐，对账 count_agree=True。
- 九桶分布：bare_noun 27 / compound_noun 8 / idiom 8 / noun_postmod 7 / gerund_source 4 / quantifier_phrase 3 / name_recipient 3 / verb_passive 1 / variant_residue 1，合计 62。

### 各形态说明
- bare_noun 27：兜底桶内最干净的主体，介词后单个裸名词无冠词（yogurt/ties/eggs/fees/allowance/food/change/sauce/extras/rewards/meat/cheese/dinner/snowshoes/clothes/cds/coffee/peaches/plums/apricots/fruit/jello/pencils/weekdays/tickets）。实体量纲身份仍待上层标注。
- compound_noun 8：两词名词定语加名词（overtime pay/party supplies/dress shirts/squirt guns/water balloons/BMX bikes/dry cleaning 两条）。中心词主从与定语词性边界留上层。
- idiom 8：固定成语 in all 四条、in total 四条，宾语是封闭词而非实体量纲；字符层可由 head 为 in、单词 all 或 total 初分。
- noun_postmod 7：实体名词加后置介词短语或定语从句黏连（gifts for his friends/wages for its employees/food a day/visits at the museum 等）。实体与后续修饰的切分边界留上层。
- gerund_source 4：名词化动名词（babysitting/streaming），或 from 后 not 加动名词（not working）；其中 mowing the lawn to afford… 为动名词领头且后黏完整小句，动作来源与后续叙述的切分边界留上层。
- quantifier_phrase 3：all 引导的量词短语（all of its contract employees/all the items he wants to buy/all the baskets of food）。首词 all 是量词而非成语宾语；1000 因 all 不在限定词、代词集合落进 noun_plain。
- name_recipient 3：to 后样本内候选人名（Ali/Jayden/Jack）。normalize 后小写串无法判专有名词，上生产须上层词性或词表，本桶只列已见候选。
- verb_passive 1：被动或不定式小句（be paid by each person），宾语是动作过程而非实体，须上层叙述边界判据。
- variant_residue 1：拼写变体或残词（thee 这类冠词异写），词表归一与扩样覆盖待上层。

## 关键结论
1. noun_plain 看似是同一堆裸名词，剥开后仍分九种身份：真正单个实体名词只占约四成（27/62）；其余是复合名词、成语、后置修饰、动名词、量词短语、人名、被动小句、异体残词。兜底桶不是同质集合。
2. 两条字符层可初分的较稳线索：成语可由 head 为 in 加单词 all 或 total 命中；量词短语可由 all 领头且多词命中。人名与动名词身份字符层判不准，不能在清洗层硬收。
3. 复合名词的定语与中心词、实体加后置修饰的切分、动名词领头小句的边界，都是上层语义问题；字符正则继续在这一桶改口径没有安全增益。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选名表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1001_noun_plain_subkind_scan.json，8641B，md5 e633ab0ffc4a6cc238cd690a01b13349，双端一致。
- 与 1000 noun_plain 条数 62 对账一致；单元测试 12/12 通过。
- 脚本 p1001_noun_plain_subkind_scan.py，本地未上仓；复用 980/994/997/1000 原型函数，未改生产脚本。

## 待扩样
- 人名接收者的专有名词身份识别，待上层词性或词表标注，样本内候选名表不可直接上生产。
- 动名词与普通名词边界、动名词领头后黏小句的切分，待扩样复核。
- 复合名词定语与中心词主从、实体后置修饰是否剥离，待上层语义判据。
- 量词短语 all 的后续结构、被动小句与实体宾语的分界，待扩样本回归。
- 拼写变体（thee 这类冠词异写）待词表归一扩样覆盖。
