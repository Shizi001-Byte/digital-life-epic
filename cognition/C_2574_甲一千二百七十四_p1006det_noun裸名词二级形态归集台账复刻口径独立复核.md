# C_2574 甲一千二百七十四 · p1006 det_noun bare_noun 裸名词二级形态归集台账复刻口径独立复核

## 轮次与定位
1079 轮离线复核，纯本地静态。承接 1073 到 1078 轮 answer 侧词法子类台账复核线，本轮复核第七册：p1006 盘的是 p1002 落进 det_noun 八桶里 bare_noun 桶的全部 31 行，剥到单个 core 名词后按语义身份五桶加字符形态二级归集。复核复刻原始脚本口径，独立重扫 gsm8k_test.jsonl 的 answer，与存量台账逐项对账，确认无数据漂移。台账落盘 p1079_p1006_recheck.json（md5 b9b5a9761a9bf15ad26c6e8c528054eb，6007B，双端一致，不上仓）。

## 复刻口径
数据源 gsm8k_test.jsonl，answer 字段，1319 行。归集链沿用 p1002：answer 按换行与回车拆段；段内含等号才取；取第一个等号右侧；剥残渣；normalize；extract_trailing 判为 bare_num；p997 classify 判为 prep_phrase；p1000 classify_object 判为 det_noun；p1002 classify_det_noun 判入八桶之一。上游 p980 normalize、p994 strip_residue 与 extract_trailing、p997 classify、p1000 classify_object、p1002 classify_det_noun 是口径源头，复核脚本直接 import 复用，不另立；p1006 的语义身份五桶与复数形态判定独立落地。

二级归集两层：语义身份人工定性五桶——concrete_object 可见可触的物品食材设备容器场所不动产，measure_unit 份量集合份额配对单位，abstract_noun 非实体的经济服务交易条目，event_noun 活动行程测验，person 指人亲属；字符形态另一层记 plural 与 singular，复数判据为词长大于 3、以 s 结尾且不以 ss 或 ing 结尾。语义身份字符层不可分，本轮五桶标签是样本内人工词表，不写进生产 UNIT_WORLD 与判据。

## 对账结果
全表 n 等于 1319，bare_noun 归集 31 行。二级五桶分布、单复形态、槽位分布、三十一条样本逐桶的行号尾巴 core 词与标签、与 p1002 bare_noun 计数的对账（31 对 31、count_agree 真），三十条单位测试回放 30/30，全部与存量台账一致，all_match 为真。派生闭合：五桶合计等于形态合计等于槽位合计等于总行数 31；抽样条数不超过总行数；与 p1002 存量计数一致。人工逐条过完 31 行，按规则集独立判定，与台账逐条对得上，防空转假通过。

分布：concrete_object 17、measure_unit 5、abstract_noun 4、event_noun 4、person 1。形态 singular 21、plural 10。槽位 prep 29、det_lead 2。

三十一条明细：measure_unit 五条为 row43 serving、row338 group、row438 serving、row540 share、row584 pair；abstract_noun 四条为 row137 bill、row201 salary、row1226 services、row1293 sales；concrete_object 十七条为 row158 pens、row158 notebooks、row188 bag、row302 food、row384 land、row533 printer、row604 arcade、row785 lunch、row837 purse、row870 groceries、row873 bolts、row944 yams、row944 carrots、row999 watermelon、row1115 books、row1161 land、row1197 cognac；event_noun 四条为 row189 rides、row788 trip 两段、row1021 quiz；person 一条为 row1233 uncle。复数十条为 pens、notebooks、services、sales、groceries、bolts、yams、carrots、books、rides。

## 关键发现
第一，台账存量无数据漂移。复刻同一归集链重扫，命中行、语义桶、形态、槽位与抽样行逐项对得上，p1006 普查结论可作为后续复核的可靠基准。

第二，bare_noun 是 core 长度只剩一个单词的裸名词。前面几层剥掉限定词、后置修饰、复合成分、形容词定语后，剩下的单个实体名词落进这一桶；它与 compound_noun 两词复合、noun_postmod 带后置修饰、unit_time 单位时段在同一层级互斥，边界由 core 词序列长度与形态决定。

第三，语义身份是这一层分不动的部分。同一个单词是具体物品还是份量单位、是经济条目还是活动行程、是亲属称谓还是人名，字符形态看不出，必须靠上层词性标注、专有名词标注与上下文语义。本轮五桶标签只在样本内人工定性，表外词例不进词表，上生产前须更大样本复核兜底回退零负向迁移。

第四，复数形态是字符层唯一可初分的语法线索。以 s 结尾且排除 ss 与 ing 后，能分出单复数；但复数不等于宾语身份，单数也不代表抽象或量词，形态只提供一个旁证，不参与语义桶判定。

第五，同一段叙述里同一词形可能出现两段或两词。row158 同时有 pens 与 notebooks 两个对象，row944 同时有 yams 与 carrots，row788 trip 在两段等号行里各出现一次（一条带句点一条不带）；归集按行不按题去重，多重集逐条配对，不能只看题号计数。

## 边界存疑
- 量词与被计量对象边界：serving、group、share、pair 本身不是独立实体，真假量纲身份待上层词表复核。
- 场所与物品同桶：arcade 这类场所身份待上层细分。
- 抽象名词与具体票据边界：bill 类与上下文定性待上下文标注。
- 活动名与活动现场宾语边界：rides、trip、quiz 待上层语义判据。
- 人名与亲属称谓身份：uncle 样本内仅一例，须上层词性与专有名词标注。
- 复数判据只覆盖样本内已见词例；不规则复数、词尾同形例外待上层。

## 口径瑕疵与待办
- p1006 是 answer 侧十册词法子类台账第七册（p1000 到 p1006 已收口），p1007、p1008、p1009 同路线待逐册复核。
- 阶段判断：样本内离线复核，不构成 B 命题新的救回或误伤证据，不解锁 300 样本扩样。纪律不变：GSM8K 分步标注未核清，不开跑 300。
