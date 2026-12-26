# C_2501 甲一千一百六 · det_noun bare_noun 单个裸名词二级归集

## 轮次与定位
1006 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 106 条分八桶；1003 钻 noun_postmod、1004 钻 compound_noun、1005 钻完 adj_noun、possessive_residue、residual、pron_object 四个小桶。本轮补正交最后一层，把仅剩的 bare_noun 31 条——剥到单个 core 名词的那一类——逐条二级定性。至此 det_noun 八桶全部完成二级归集。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing、997 classify、1000 classify_object、1002 classify_det_noun。
- 范围：1002 bare_noun 桶全表样本，core 长度为 1 的单个裸名词。
- 二级判定：按语义身份人工标五桶——concrete_object（物品/食材/设备/容器/场所/不动产）、measure_unit（份量/集合/份额/配对单位）、abstract_noun（经济/服务/交易条目）、event_noun（活动/行程/测验）、person（指人亲属）；另记字符形态 plural（以 s 结尾，排除 ss 与 ing）/ singular。
- 关键边界：具体与抽象、量词与被计量对象、活动名与现场宾语、指人身份，字符层都不可分，须上层词性标注或词表；本轮词表仅样本内人工定性，不写进生产词表。

## 全表归集结果（gsm8k 1319 题）
- 归集面 31 条，与 1002 bare_noun 条数对账一致，count_agree=True。
- 二级分布：concrete_object 17；measure_unit 5；abstract_noun 4；event_noun 4；person 1。
- 字符形态：singular 21；plural 10。
- 槽位：prep 29；det_lead 2。

### 各类型说明
- concrete_object 17：可见可触的物品、食材、设备、容器、场所或不动产（pens、notebooks、bag、food、land、printer、purse、groceries、bolts、yams、carrots、watermelon、books、cognac、lunch、arcade 等）。场所与物品暂同桶，场所身份待上层细分。
- measure_unit 5：份量、集合、份额或配对单位（serving 两条、group、share、pair），本身不是独立被计量实体；与既往候选量词 pair、piece、pack 同族，真假量纲身份待上层词表复核。
- abstract_noun 4：非实体的经济、服务或交易条目（bill、salary、services、sales）；与具体票据边界待上下文定性。
- event_noun 4：活动、行程或测验（rides、trip 两条、quiz）；活动名与活动现场宾语边界待上层语义判据。
- person 1：指人亲属（uncle）；人名与亲属称谓身份须上层词性或专有名词标注，样本内仅一例。

## 关键结论
1. 裸名词看着是最朴素、最干净的一类，内部并不同质：物品、计量单位、抽象条目、活动、指人五种身份混在同一桶里；单复数这种外在形态标记不等于宾语身份。
2. 字符层在这一层只能初分单复数（s 结尾，排除 ss、ing）；语义身份（具体/抽象/量词/活动/人）没有稳定字符线索，继续在正则层硬切没有安全增益。
3. 量词单位与被计量对象是同族相邻概念：pair、serving、group、share 既像单位也像名词，是否从宾语侧剥离，须上层按量纲词表与上下文判定，不能凭字符形归一刀切。
4. 与既往一致：本轮仍是全表形态归集与反例面盘点，候选词表与标签只落台账，上生产前须在更大样本复核兜底回退仍零负向迁移。

## 台账与回归
- 台账 p1006_bare_noun_subkind_scan.json，10900B，md5 300c09cbecae9326bec9313ac40f737c，双端一致。
- 与 1002 bare_noun 条数 31 对账一致；单元测试 30/30 通过（trip 同 row 同词两条共用一条定性）。
- 脚本 p1006_bare_noun_subkind_scan.py，本地未上仓；复用 1002 原型函数，未改生产脚本。

## 待扩样
- 形容词与名词定语边界、颜色词与材料或气味定语同形混杂，待上层词性标注。
- 量词 pair、serving、group、share 真假量纲身份，待上层词表与上下文复核。
- 抽象条目与具体票据边界、活动名与现场宾语边界，待上层语义判据。
- 人名与亲属称谓专有名词身份，待上层词性或命名实体标注。
- 场所与物品细分、复数形态与宾语身份解耦，待更大样本回归。
- 本轮候选句法标签上生产前，待更大样本复核兜底回退零负向迁移。
