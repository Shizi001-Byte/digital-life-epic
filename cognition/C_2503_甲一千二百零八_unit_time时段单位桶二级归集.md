# C_2503 甲一千二百零八 · unit_time 时段单位桶二级归集

## 轮次与定位
1008 轮离线归集，纯本地，未采模型链、未调云端 API、未改生产脚本。1002 把 det_noun 106 条分八桶，1003 至 1007 钻完七组并做跨桶回扫；1007 确认唯一未钻二级桶是 unit_time 33 条。本轮沿用 1002 归集链路，只取 unit_time 桶做二级形态归集：时段词身份、冠词形态、单复数、语义角色先验。

## 归集口径
- 沿用 1002 链路：p980 normalize、p994 extract_trailing、p997 prep_phrase、p1000 det_noun、p1002 classify_det_noun，不重跑分类、不新增一级桶。
- 角色先验由槽位触发：prep 槽归 time_period_total（for the year、in a month 这类时段内合计或分摊额）；det_lead 槽归 per_time_rate（X a year 这类单位时间速率或单价额）。
- 冠词取 tail 内首个 a、an、the、one；单复数按词形初分。
- 角色先验来自槽位，字符层不做最终语义判定；速率单位与实物量纲身份、时段短语是否从数值宾语侧剥离，留上层语义与词表标注。

## 归集结果（gsm8k 1319 题，全量 33 条）
- 语义角色：per_time_rate 27 条，time_period_total 6 条。
- 时段词分布：year 9、week 6、month 7、day 4、hour 5、night 2。
- 冠词形态：a 25、an 5、the 2、one 1。
- 单复数：singular 33，未见复数时段词。
- 角色按时段词分解：
  - per_time_rate 27：year 5、day 3、week 6、month 6、hour 5、night 2。
  - time_period_total 6：year 4、month 1、day 1。
- 对账：1002 unit_time 33，本轮 33，count_agree 为 true；单元测试 6/6 通过。

## 观察要点
1. 槽位与角色在本样本内一一对应：6 条 prep 全部是时段合计，27 条 det_lead 全部是单位时间速率；这是样本内先验，不是字符层可固化的判定规则，扩样可能出现反例。
2. an 只出现在 hour 前（元音起始）；the 与 one 只出现在 prep 合计条；a 覆盖其余。冠词形态可作为弱辅助线索。
3. 同一个时段词在两类角色里都出现：year 既有 5 条速率额，也有 4 条时段合计；不能仅凭时段词判断语义角色，必须看槽位或上下文。
4. 样本内全部单数，复数形态（years、weeks、months 等）本轮未见，留扩样复核。

## 关键结论
- unit_time 桶二级归集完成后，det_noun 八桶二级形态归集全部钻完；后续收口重点转回上层判据 A、B、B2 与两条修正路径的扩样复核，以及各候选句法标签上生产前的零负向迁移回归。
- 时段短语无论速率还是合计，都不是实物量纲；数值宾语侧剥离时，速率单位须与实物对象分开标注，避免把时间单位当成被计量的东西。

## 台账与回归
- 台账 p1008_unit_time_subkind_scan.json，13516B，md5 3cf8029b70603e6e0f252f93ce665522，本地与权威 reports 双端一致。
- 脚本 p1008_unit_time_subkind_scan.py 本地未上仓；只读既有题面与归集链路，未改生产脚本。

## 待扩样
- 槽位到角色的先验关系在更大样本是否稳定，有无 prep 出速率、det_lead 出合计的反例。
- 复数时段词、缩写变体（yr、wk、hr 等）覆盖待补。
- per-time 速率单位与实物量纲边界、时段短语剥离边界，待上层语义与词表标注后回归。
- 候选时段词表上生产前，待更大样本复核兜底回退零负向迁移。
