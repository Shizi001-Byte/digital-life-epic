# C_2572 甲一千二百七十二 · p1004 compound_noun 前置定语词性归集台账复刻口径独立复核

## 轮次与定位
1077 轮离线复核，纯本地静态。承接 1076 轮 p1003 的二级归集，本轮复核 answer 侧第五册：p1004 盘的是 p1002 落进 compound_noun 桶的那 13 行，在两词 core 上按前置定语（core[0]）的字符与词级形态做二级归集。复核复刻原始脚本口径，独立重扫 gsm8k_test.jsonl 的 answer，与存量台账逐项对账，确认无数据漂移。台账落盘 p1077_p1004_recheck.json（md5 f278b952c043c92868e9a808ecbffa6e，5447B，双端一致，不上仓）。

## 复刻口径
数据源 gsm8k_test.jsonl，answer 字段，1319 行。归集链沿用 p1000：answer 按换行与回车拆段；段内含等号才取；取第一个等号右侧；剥残渣；normalize；extract_trailing 判为 bare_num；p997 classify 判为 prep_phrase；p1000 classify_object 判为 det_noun；p1002 classify_det_noun 判为 compound_noun；再进 p1004 前置定语二级归集。上游 p980 normalize、p994 strip_residue 与 extract_trailing、p997 classify、p1000 classify_object、p1002 classify_det_noun 是口径源头，复核脚本直接 import 复用，不另立；p1004 自己的分类规则与人工对照闭集表独立落地。

二级归集按下列规则逐槽判定：core 词数不等于二归兜底残项 residual_compound；core[0] 以 ing 后缀结尾归动名词定语 gerund_attrib；其余两词归普通名词定语 noun_attrib。另有两份人工对照名单，只单列标记、不进自动判据词表：复合粘着首词 piggy（piggy bank）、-y 派生形容词首词 fruity（fruity scents）。

## 对账结果
全表 n 等于 1319，compound_noun 归集 13 行。槽位分布 prep 13；两类 attrib_dist 的键集合、各计数、most_common 次序、每子类前若干条抽样行号、尾巴与 core 词序列、与 p1002 compound_noun 桶的对账（13 对 13、count_agree 真）、十三条单位测试重算 13/13，全部与存量台账一致，all_match 为真。派生闭合：两类合计等于总行数；抽样条数等于 min(计数,10)。人工逐条过完 13 行，按规则集独立判定子类，与台账逐条对得上，防空转假通过。

两类分布：noun_attrib 11、gerund_attrib 2，合计 13。

## 关键发现
第一，台账存量无数据漂移。复刻同一归集链重扫，命中行、子类、抽样行与原文逐项对得上，p1004 普查结论可作为后续复核的可靠基准。

第二，这一层切的是复合名词的前置定语身份。上一层只认出两词 core 是复合名词，这一层区分前词是动名词作定语还是普通名词作定语。可稳定落到字符层的线索只有 ing 后缀：shopping trip、gardening store 两条动名词据此识别；其余十一条前词都归普通名词定语。

第三，-y 后缀在字符层切不开三种身份。delivery man 的 delivery、vanilla scents 的 vanilla、fruity scents 的 fruity、jogger jeans 的 jogger，词尾形态相近，但 delivery 是名词、vanilla 是名词、fruity 是 -y 派生形容词、jogger 是名词兼产品名；piggy bank 的 piggy 更是粘着复合成分，不能独立作定语。后缀本身没有稳线索，自动判据只能落 noun_attrib，形容词与粘着成分靠人工对照名单单列，词性身份留上层词性标注与词表判据。

第四，人工对照标记与自动判据分开。piggy、fruity 两份名单只在台账里标出对应行，不写进自动分类规则；避免把个别词例固化成词表，上生产前须在更大样本复核零负向迁移。

第五，抽样字段仍是截断前若干条的口径，不能拿抽样条数当全量计数。noun_attrib 共 11 条，抽样只存前 10 条，第 11 条 place settings 不在抽样内；对账派生闭合须按抽样条数等于 min(计数,10) 核对，不能要求抽样等于全量。

## 边界存疑
- 动名词定语与现在分词作定语的边界，样本内只靠 ing 后缀初分，留上层句法判据。
- 普通名词定语内部：名词兼形容词、品牌产品名、亲属与身份称谓，字符层不可辨，留上层标注。
- -y 派生形容词、名词、粘着语素三者的区分，后缀线索不足，不进自动词表。
- 复合词主从、用途与来源身份，留上层语义判据。
- 本表标签与候选名只落台账，不写进生产词表；上生产前须在更大样本复核零负向迁移。

## 口径瑕疵与待办
- 抽样截断口径已在台账 derived 字段标明，后续复核同类台账沿用 min(计数,10) 口径。
- p1004 是 answer 侧十册词法子类台账第五册（p1000、p1001、p1002、p1003、p1004 已收口），p1005 到 p1009 同路线待逐册复核。
- 阶段判断：样本内离线复核，不构成 B 命题新的救回或误伤证据，不解锁 300 样本扩样。纪律不变：GSM8K 分步标注未核清，不开跑 300。
