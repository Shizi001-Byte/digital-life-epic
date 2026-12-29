# C_2571 甲一千二百七十一 · p1003 noun_postmod 后置修饰句法类型归集台账复刻口径独立复核

## 轮次与定位
1076 轮离线复核，纯本地静态。承接 1075 轮 p1002 的三级归集，本轮复核 answer 侧第四册：p1003 盘的是 p1002 落进 noun_postmod 桶的那 21 行，在剥掉限定词层得到 core 之后，再按 core 词序列的句法类型做二级归集。复核复刻原始脚本口径，独立重扫 gsm8k_test.jsonl 的 answer，与存量台账逐项对账，确认无数据漂移。台账落盘 p1076_p1003_recheck.json（md5 5d6f30453e17d9b0613b67d9efb4e5d4，5748B，双端一致，不上仓）。

## 复刻口径
数据源 gsm8k_test.jsonl，answer 字段，1319 行。归集链沿用 p1000：answer 按换行与回车拆段；段内含等号才取；取第一个等号右侧；剥残渣；normalize；extract_trailing 判为 bare_num；p997 classify 判为 prep_phrase；p1000 classify_object 判为 det_noun；p1002 classify_det_noun 判为 noun_postmod；再进 p1003 二级句法归集。上游 p980 normalize、p994 strip_residue 与 extract_trailing、p997 classify、p1000 classify_object、p1002 classify_det_noun 是口径源头，复核脚本直接 import 复用，不另立；p1003 自己的闭集表与分类顺序独立落地。

二级归集按下列优先级逐槽判定，靠前命中优先：core 为空归兜底残项；core 中段（非句首）出现 be 动词归谓语叙述小句 narrative_clause；core 含 and 归并列黏连 coord；core 含 per 归实体加比率后缀 per_unit_postmod；槽位为 det_lead 且 core 首词属时段单位词归时段后缀 PP time_pp；core 含主格 he 或 she 归定语从句 relclause；core 含 to 归不定式小句 inf_clause；core 含 of 归 of 量词属格嵌套 PP_nest；core 含其余介词归普通后置介词短语 PP_postmod；其余兜底 residual_postmod。闭集表：主格主语 he、she；be 动词 is、are、be、been、am；普通介词 for、of、in、on、at、from、by、as、with；时段单位沿用 p1002 的 year、week、month、hour、day、night。所有格 his、her、its 出现在 PP 内不触发关系从句。

## 对账结果
全表 n 等于 1319，noun_postmod 归集 21 行。槽位分布 prep 17、det_lead 4；八子类 postmod_dist 的键集合、各计数、most_common 次序、每子类前若干条抽样行号、尾巴与 core 词序列、与 p1002 noun_postmod 桶的对账（21 对 21、count_agree 真）、十三条单位测试重算 13/13，全部与存量台账一致，all_match 为真。派生闭合：八子类合计等于总行数；抽样条数等于 min(计数,10)。人工逐条过完 21 行，按规则集独立判定子类，与台账逐条对得上，防空转假通过。

八子类分布：time_pp 4、PP_postmod 4、relclause 3、PP_nest 3、per_unit_postmod 3、inf_clause 2、coord 1、narrative_clause 1，合计 21。

## 关键发现
第一，台账存量无数据漂移。复刻同一归集链重扫，命中行、子类、抽样行与原文逐项对得上，p1003 普查结论可作为后续复核的可靠基准。

第二，二级归集是在 noun_postmod 桶内再切句法身份。上一层只认出实体拖着一串后置修饰，这一层区分拖的是定语从句、并列项、比率后缀、时段补语、介词嵌套、不定式还是叙述小句。切分依据仍是字符与词级线索：主格代词、系动词位置、并列连词、per、to、of、普通介词各自落在优先级不同的位置。

第三，优先级交叉是本轮最容易落错槽的地方。同一 core 可同时踩中多条线索，靠前规则先归。样本里：定语从句一条 core 同时含 to，但 relclause 优先级高于 inf_clause，先归关系从句；of 嵌套一条 core 同时含普通介词 for，PP_nest 优先于 PP 兜底；时段后缀一条 core 同时含 to 与 his，time_pp 优先于不定式，且 his 是所有格不触发关系从句。顺序不能调换，否则边界样本落错槽。

第四，叙述小句靠 be 动词落在中段识别。唯一一条 plants are flowering plants，be 出现在 core[1:] 而非句首，是叙述前缀或小句混入，与围栏等式层无关；把 be 限定在中段而非首词，是为了避免句首 be 动词的误触发。

第五，抽样字段仍是截断前若干条的口径，不能拿抽样条数当全量计数。对账派生闭合须按抽样条数等于 min(计数,10) 核对，不能要求抽样等于全量。

## 边界存疑
- 关系从句仅靠主格 he、she 初分；关系代词 who、which、that 未在本表触发，边界留上层词性与句法判据。
- inf_clause 里的 to 是不定式标记还是介词，样本内统一归不定式，待上层区分。
- PP_nest 里 of 后宾语与中心词主从、量词结构剥离，留上层语义判据。
- PP_postmod 的介词宾语真假实体与量纲身份，留上层标注。
- coord 并列项的主从与并列项身份，留上层。
- time_pp 时段词与后置成分剥离边界，与 p1002 unit_time 同属时段族，留上层复核。
- 本表标签与候选名只落台账，不写进生产词表；上生产前须在更大样本复核零负向迁移。

## 口径瑕疵与待办
- 抽样截断口径已在台账 derived 字段标明，后续复核同类台账沿用 min(计数,10) 口径。
- p1003 是 answer 侧十册词法子类台账第四册（p1000、p1001、p1002、p1003 已收口），p1004 到 p1009 同路线待逐册复核。
- 阶段判断：样本内离线复核，不构成 B 命题新的救回或误伤证据，不解锁 300 样本扩样。纪律不变：GSM8K 分步标注未核清，不开跑 300。
