# C_2569 甲一千二百六十九 · p1001 noun_plain 兜底桶三级归集台账复刻口径独立复核

## 轮次与定位
1074 轮离线复核，纯本地静态。承接 1073 轮 p1000 的二级归集台账，本轮往下走一层：p1001 盘的是 p1000 落进 noun_plain 兜底桶的那 62 行，在桶内再按宾语词序列形态做三级归集。复核复刻原始脚本口径，独立重扫 gsm8k_test.jsonl 的 answer，与存量台账逐项对账，确认无数据漂移。台账落盘 p1074_p1001_recheck.json（md5 4c1af45af75fb0124a35b82d74c51ce0，14657B，双端一致，不上仓）。

## 复刻口径
数据源 gsm8k_test.jsonl，answer 字段，1319 行。归集链沿用 p1000：answer 按换行与回车拆段；段内含等号才取；取第一个等号右侧；剥残渣；normalize；extract_trailing 判为 bare_num；p997 classify 判为 prep_phrase；p1000 classify_object 判为 noun_plain；再进 p1001 三级归集。上游 p980 normalize、p994 strip_residue 与 extract_trailing、p997 classify、p1000 classify_object 是口径源头，复核脚本直接 import 复用，不另立；p1001 自己的闭集表与分类顺序独立落地。

三级归集剥首介词后看宾语词序列，按下列优先级逐槽判定，靠前命中优先：异体残词 variant_residue、人名接收者 name_recipient、固定成语 idiom、量词短语 quantifier_phrase、被动不定式小句 verb_passive、名词化动名词 gerund_source、实体加后置修饰 noun_postmod、复合名词 compound_noun、兜底裸名词 bare_noun。闭集表：候选人名 ali、jayden、jack；成语封闭词 all、total；量词引导词 all；被动领头 be、been；动名词以 ing 收尾或 from 后接 not；后置修饰信号表含介词、连词、系动词、物主代词、冠词、关系代词等十九词。超出闭集的形态落兜底裸名词。

## 对账结果
全表 n 等于 1319，noun_plain 归集 62 行。九子类 sub_dist 的键集合、各计数、most_common 次序、每子类前若干条抽样行号与尾巴、与 p1000 noun_plain 桶的对账（62 对 62、count_agree 真）、十二条单位测试重算 12/12，全部与存量台账一致，all_match 为真。人工抽查复合名词、裸名词、动名词来源、后置修饰、量词短语、人名接收者、成语、被动小句、异体残词各一条，按规则集独立判定子类，与台账逐条对得上，防空转假通过。

九子类分布：bare_noun 27、compound_noun 8、idiom 8、noun_postmod 7、gerund_source 4、quantifier_phrase 3、name_recipient 3、verb_passive 1、variant_residue 1，合计 62。

## 关键发现
第一，台账存量无数据漂移。复刻同一归集链重扫，命中行、子类、抽样行与原文逐项对得上，p1001 普查结论可作为后续复核的可靠基准。

第二，三级归集是二级兜底桶内的再分，分类顺序本身就是判据。同一个宾语首词若跨闭集，靠前命中的那一类优先；例如 all 同时在成语封闭词与量词引导词表里，head 为 in 且单词时先判成语，head 为其他介词时才判量词短语。优先级顺序不能调换，否则边界样本会落错槽。

第三，抽样字段是截断前若干条的口径，不能拿抽样条数当全量计数。bare_noun 共 27 行，抽样只存前 10 条；其余子类计数均不超过 10。对账时派生闭合须按抽样条数等于 min(计数,10) 核对，不能要求抽样条数等于全量计数，否则会把原始截断行为误判成数据漂移。

第四，兜底桶再分仍是字符层初分。人名接收者在 normalize 后是小写串，字符层判不了专有名词身份；动名词与普通名词边界、后置修饰是否剥离、复合名词主从，都须上层词性与语义判据。本轮标签与候选名表只落台账，不写进生产词表。

## 边界存疑
- 候选人名表是样本内已见候选，扩样后遇到新名字仍落兜底，须上层词表补录。
- gerund_source 里动名词领头且后黏完整小句的，动作来源与后续叙述的切分边界留上层。
- noun_postmod 里实体名词与后置介词短语、定语从句的切分边界留上层。
- variant_residue 仅见 thee 一类冠词异写，词表归一与扩样覆盖待上层。

## 口径瑕疵与待办
- 抽样截断口径已在台账 derived 字段标明，后续复核同类台账沿用 min(计数,10) 口径。
- p1001 是 answer 侧十册词法子类台账第二册，p1002 到 p1009 同路线待逐册复核。
- 阶段判断：样本内离线复核，不构成 B 命题新的救回或误伤证据，不解锁 300 样本扩样。纪律不变：GSM8K 分步标注未核清，不开跑 300。
