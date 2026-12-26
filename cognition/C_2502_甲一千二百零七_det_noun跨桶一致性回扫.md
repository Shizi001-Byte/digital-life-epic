# C_2502 甲一千二百零七 · det_noun 八桶跨桶一致性回扫

## 轮次与定位
1007 轮离线回扫，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 106 条分八桶，1003 至 1006 先后钻完 noun_postmod、compound_noun、adj_noun、possessive_residue、residual、pron_object、bare_noun 七组共 73 条二级。本轮不新增分类，专门做跨桶一致性回扫：核对各桶条数对账、查跨桶歧义双归、汇总二级分布、标出未钻缺口。

## 回扫口径
- 一级基准：1002 full_table.sub_dist 八桶合计 106。
- 全量基准：各子台账 full_table 分布字段求和（1003 postmod_dist、1004 attrib_dist、1005 sub_dist、1006 sub2_dist），不用 samples 条目数当全量。
- 展示口径：samples 列表条数单列，与全量基准分开记；样本展示截断不记为分类缺口。
- 双归判定：键为 (row, tail 归一化，去首尾标点小写)，一个键落在两个及以上不同一级桶才记跨桶歧义双归；桶内同键重复记为归一化碰撞，另行标注。

## 回扫结果（gsm8k 1319 题）
- 一级合计 106；已钻七组全量 73；未钻 unit_time 33。
- 七已钻桶全量条数与 1002 基准逐桶对账一致；四个子台账自带 reconcile count_agree 均为 true。
- 跨桶歧义双归：0 条。
- 桶内同键归一化碰撞：1 条，bare_noun row 788 tail 为 his trip 的两条片段，同属 event_noun，是同 row 并列片段加尾标点差异，非跨桶双归。
- 展示截断缺口：1 处，compound_noun 的 noun_attrib 全量 11、samples 展示 10，缺 place settings；原因是 1004 脚本 samples 桶内取前 10 条展示，分类条数以 attrib_dist 全量 11 为准，不是分类漏判。

## 二级汇总
- noun_postmod 21：relclause 3、PP_nest 3、inf_clause 2、time_pp 4、coord 1、per_unit_postmod 3、PP_postmod 4、narrative_clause 1。
- compound_noun 13：noun_attrib 11、gerund_attrib 2。
- adj_noun 3：adj_attrib 3。
- possessive_residue 2：possessive_clean 1、possessive_narrative 1。
- residual 2：residual_verb_narrative 1、residual_adj_compound3 1。
- pron_object 1：pron_object 1。
- bare_noun 31：concrete_object 17、measure_unit 5、abstract_noun 4、event_noun 4、person 1。
- unit_time 33：尚未二级归集，为时段或比率宾语，是本轮回扫确认的唯一待补桶。

## 关键结论
1. 台账核验要区分两个口径：分类全量条数看分布字段，samples 只是展示列表，可能被截断；只数 samples 条目会把展示截断误判成分类缺口。
2. 归一化碰撞不等于歧义双归：同 row 多片段、尾标点或单复数差异会归一到同一键，先看是否同桶同归属，再判是否需要上层切分。
3. 跨桶一致性回扫是分类收口前的必要一步：单桶钻完各自对账不够，还要横向查有没有同一条落进两个桶、有没有桶间口径漂移；本轮七组横向对账干净，无重复归属。
4. unit_time 33 条是 det_noun 下唯一未钻二级的桶，下一轮可离线做样本定性；时段词身份与是否剥离仍留上层词表与上下文判据。

## 台账与回归
- 台账 p1007_det_noun_crossbucket_reconcile.json，6209B，md5 763983e213b895bb104b054c71e9a0fb，本地与权威 reports 双端一致。
- 单元测试 15/15 通过；脚本 p1007_det_noun_crossbucket_reconcile.py 本地未上仓；只读既有台账 json，未改生产脚本。

## 待扩样
- unit_time 33 条二级定性：时段词与比率单位、单复数形态、是否从宾语侧剥离，待离线样本归集后上层复核。
- 各已钻桶候选句法标签上生产前，待更大样本复核兜底回退零负向迁移。
- 1004 展示截断仅影响台账展示，后续补全 samples 时可把 place settings 补列；不影响 1004 归集结论。
