# C_2367 甲六百一十七 · 两载体 vp 集合对终值（model_final / gold_final）成员关系静态台账 · mf_in 与路径分类互证一致

## 一、起因

870 收口了 vp 字段层健全性，871 收口了 vp 数值量纲与线索方向。再下一层是「落值点集合跟题内终值到底是什么关系」：等式围栏采到的右值集合里，有没有模型最终取值 mf、有没有金标 gf；mf 一旦被采到，落点是不是序列末成员；同一道题里有没有同一个值被反复落点。这一层纯本地静态、不加载模型、不花 API，脚本不调用 `re`，判定全在代码侧。

## 二、方法

- 输入：`p761_value_points.jsonl`（v3 新采样，20 行）、`p762_value_points.jsonl`（v4 旧链重放，20 行）。
- 口径：
  1. 数值容差 1e-6；`model_final` / `gold_final` 为 None 时记 None，不参与成员计数；
  2. vp 已按 line 升序落盘，末成员取 `vp[-1]`；
  3. `mf_in`：mf 是否落在 vp.value 集合内；`gf_in`：gf 同理；
  4. `last_eq_mf` / `last_eq_gf`：末成员 value 是否等于 mf / gf；
  5. `dup`：同一题 vp.value 去重后个数小于成员个数，列出重复值；
  6. 按 `model_final_method`（marked / last-line / fraction）分层统计 mf_in、gf_in 率；
  7. 两载体 mf_in / gf_in / method 取值不一致的题单列。
- 脚本：`tools/p872_vp_member_membership.py`；读数：`p872_vp_member_membership.json`。
- 边界：集合成员只证「该数值在等式围栏采集到的右值集合里」，不证该行就是终值行、不证链内算术对；q11 fraction 形态 mf=None 不计；v3 正文未回存，gf_in 只在 vp 集合层比对。

## 三、读数

### 3.1 两载体汇总

| 对账项 | p761（v3） | p762（v4 replay） |
|---|---|---|
| 零 vp 题 | q8、q11 | q8、q11 |
| mf_in（分母 19，q11 mf=None） | 12 | 14 |
| gf_in（分母 20） | 11 | 12 |
| last_eq_mf | 12 | 14 |
| last_eq_gf | 11 | 12 |
| 重复落点题 | q7、q10、q16 | q7、q10、q16 |

### 3.2 按 method 分层 mf_in / gf_in

| 载体 | method | 题数 | mf_in | gf_in |
|---|---|---|---|---|
| v3 | last-line | 6 | 3 | 1 |
| v3 | marked | 13 | 9 | 10 |
| v3 | fraction:155/18 | 1 | 不计 | 0 |
| v4 | last-line | 6 | 4 | 2 |
| v4 | marked | 13 | 10 | 10 |
| v4 | fraction:155/18 | 1 | 不计 | 0 |

### 3.3 交叉分叉（v3 ↔ v4）

- mf_in 不一致：q14（v3 false / v4 true，v3 mf=0.0、v4 mf=2.0）、q19（v3 false / v4 true，v3 mf=15.0、v4 mf=1596.0）。
- gf_in 不一致：q14（v3 false / v4 true，gf 同为 2.0）；q19 两载体 gf_in 均为 true，不分叉。
- method 不一致：q14（last-line↔marked）、q16（last-line↔marked）、q18（marked↔last-line）、q19（marked↔last-line）。

### 3.4 错题锚洞集合投影

- q0：mf=0.0、gf=70000.0，两值均不在 vp 集合；vp 末成员 65000.0。
- q2：mf=100.0 在 vp，gf=160.0 不在——链内采到自己错值的等式行，金标值不在链内。
- q6：mf=12.0、gf=13.0 均不在；vp 末成员 7.5 是中间量。
- q15：mf=5.0 在 vp，gf=10.0 不在——同 q2 型，链内错值被围栏采到。
- q19 v3 特例：gf=1596.0 在 vp 末成员（gf_in=true、last_eq_gf=true），mf=15.0 不在（mf_in=false）；等式围栏采到金标值所在等式行，marked 通道没接住、兜底取 15；v4 两值都接住。

### 3.5 重复落点明细

- q7：4.0 重复（n_vp 4，去重 3）；
- q10：6.0 重复（n_vp 6，去重 4）；
- q16：20.0 重复（n_vp 4，去重 3）。

## 四、判读

1. **mf_in 与上游路径分类互证一致**：v3 mf_in 12、v4 mf_in 14，与 844 路径对账的 vp_hit 12 / 14 完全相等。「mf 落在 vp 集合」与「取值路径走 vp_hit」是同一现象的两个投影，两层台账无出入。
2. **mf 一旦被围栏采到，落点就是序列末成员**：last_eq_mf 计数等于 mf_in 计数（12/12、14/14），中间成员不重复承载终值；gf 侧同理（11/11、12/12）。这与 850「marked 链内末值与 mf 同源」、858「末候选全落尾部」相互印证。
3. **gf_in < mf_in 的差异是链内错的数值投影**：v3 11<12、v4 12<14，差异集中在 q2、q15 这类错题——模型采到自己错值的等式行，金标值不在链内；不能把「mf 在 vp 里」当成抽取正确的证据。
4. **q19 v3 是 850 口径的边界反例**：vp 末成员恰是金标值，但 mf 走了另一条抽取路径没接住；集合成员关系与末值抽取路径是两层，不能互相替代判定。
5. **重复落点是同一量分步复读**：q7/q10/q16 重复值多为终值或中间量在多行等式复现，不构成独立证据；行内多候选的具体归属仍挂起，待分词器或采集时落盘 BPE 位置。

## 五、边界与挂起

- 本轮未暴露新的量纲损坏或抽取缺陷机制，**不新增 PIT**。
- 集合成员不等于终值行身份；链内算术对错仍由错误步标注链路另核。
- n=20 道链，零观测不升格；历史 p514/p761/p762 不重跑。
- v3 正文未回存，p761 侧 gf_in 与坐标合法性不可回放；两载体 4 道分叉（q14/q17/q18/q19）延续挂起，待 v3 正文回存 + 第二权重对照。
- 重复落点是否为退化复读、是否需整句过滤，延续 774 / 861 挂起。

## 六、凭证

- 脚本：`tools/p872_vp_member_membership.py`（py_compile 通过，无 `re` 调用）。
- 读数：`p872_vp_member_membership.json`（两载体 per_question 明细 + cross 分叉清单）。
- 输入：`p761_value_points.jsonl`、`p762_value_points.jsonl`，各 20 行。
