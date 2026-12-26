# C_2495 甲一千九十五 · prep 短语介词后宾语内部形态归集

## 轮次与定位
1000 轮离线盘点，纯本地，未采模型链、未调云端 API、未改生产脚本。997 把 bare_num 尾巴里首词落停用词表的 262 条归为 prep_phrase，只按首介词归集；本轮补正交一层：剥掉首词后看宾语内部是什么形态，并把混进来的系动词、代词、冠词从介词槽里单列纠正。

## 口径
- 槽位：等式结论数字之后、行尾尾巴，抽取复用 994 extract_trailing 与 997 classify。
- 范围：997 prep_phrase 档 262 条，本轮逐条二级归类。
- 首词先分四槽：真介词 prep、比率单位 per_unit、冠词引出 det_lead、系动词代词 copula_pron。
- 介词槽内按宾语首词判：限定词、数词、动词领头、独立代词、形容词、裸名词。
- 边界：只做词级形态候选分组，不写进生产词表；词性边界、宾语是否剥离、后续叙述边界留上层语义判据。

## 全表归集结果（gsm8k 1319 题）
- 四槽分布：prep 180 / copula_pron 14 / per_unit 35 / det_lead 33，合计 262，与 997 prep_phrase 条数、首词集合完全对齐，对账 agree=True。
- 二级分布：det_noun 106 / noun_plain 62 / per_unit 33 / verb_narrative 19 / det_num_noun 14 / copula_pred 11 / det_adj_noun 4 / pro_noun 4 / pron_clause 3 / adj_noun 2 / num_noun 2 / per_unit_narr 2，合计 262。

### 各形态说明
- prep 180：真介词引出的宾语（for/on/of/in/to/from/at/by/after）。宾语内部分限定词加名词、限定词加形容词加名词、限定词加数词加名词、数词加名词、裸名词、独立代词、动词叙述。
- per_unit 33：per 加单位词（hour/day/week/pound/cup/year/month 等），与普通介词宾语正交，是比率单位槽；per_unit_narr 2 条为单位词后还黏了比较级或后续叙述（more expensive than、from selling）。
- det_lead 33：冠词、物主、指示限定词引出名词短语（a/an/the/his/this 等）。997 因首词落停用词表并入 prep_phrase，本轮单列纠正；宾语内部再分名词、形容词、数词。
- copula_pred 11：首词是系动词或助动词（is/are/was/were/has/had），其后是表语而非介词宾语。
- pron_clause 3：首词是独立代词或关系代词（he/that/who/which），引出后续小句，属叙述黏连。
- verb_narrative 19：介词后接不定式、动名词或动词谓语（to buy、selling），宾语是动作而非实体。
- det_num_noun 14：限定词加数词或序数词加名词（the first two weeks、the second year）。
- det_adj_noun 4：限定词加形容词加名词（the discounted blouses、the tattered jeans）。
- pro_noun 4：介词后独立代词宾语（them）；物主、指示限定词已归 det_lead，不在此列。
- adj_noun 2：无冠词形容词直接接名词（on red ties、green hats）。
- num_noun 2：数词加名词（two days）。
- noun_plain 62：兜底桶，介词后裸名词无冠词（yogurt/eggs/fees/meat）。桶内混杂人名接收者（to Ali/Jayden/Jack）、固定成语（in all/in total）、动名词来源（from babysitting/not working）、以及宾语后带后续短语或小句的叙述黏连。

## 关键结论
1. 997 当初因首词落停用词表并入 prep_phrase 的条目里，真正介词宾语只占多数；系动词表语、代词小句、冠词短语三类是被停用词表收进来的异槽，本轮拆出单列，避免上层把表语和小句误当介词宾语处理。
2. per 加单位词是独立的比率单位槽，不能混进普通介词宾语；单位词后黏叙述的两条须上层边界判据识别。
3. noun_plain 兜底桶内部成分最杂，裸名词、人名、成语、动名词来源、后续叙述都在里面，字符层在宾语首词处无法判边界；真假量纲身份与短语切分必须留上层。
4. 与既往一致：字符正则清洗层在 20 题样本已收口，本轮继续做全表形态归集，反例面与边界留待扩样样本复核。

## 台账与回归
- 台账 p1000_prep_object_subkind_scan.json，12226B，md5 c5462730d0d5bb74bb04d31041a79134，双端一致。
- 与 997 prep_phrase 条数 262、首词集合对账一致；单元测试 12/12 通过。
- 脚本 p1000_prep_object_subkind_scan.py，本地未上仓；复用 980/994/997 原型函数，未改生产脚本。

## 待扩样
- noun_plain 内人名接收者、固定成语、动名词来源、后续叙述的边界切分，待上层语义/词表标注。
- verb_narrative 不定式与动名词宾语的剥离边界，待扩样复核。
- per_unit 单位词表（hour/day/week/pound/cup/year/month 等）上生产前，须在更大样本复核兜底回退仍零负向迁移。
- 拼写变体（thee 这类冠词异写）待词表归一扩样覆盖。
