# C_2360 甲六百一十 · bad_detail 逐段条数配对与 entry 结构对账 20/20 · n_bad 双路径一致

## 一、起因

864 轮核了标注字段的长度口径、下标对齐、bd 段数与 n_bad 求和，但还有一层没单独对账：压缩列表 `bad_detail` 里每一段的内层条数，是否等于 `bad_counts` 对应非零段的计数值；以及每条 entry 的结构是否始终是 `[算式串, 复算期望值]`。本轮在纯本地、不加载模型、不花 API 的前提下，复刻上游 `p514_run.py` 第 69–76 行采集口径，对 20 道 v4 旧链做这一层静态对账。

## 二、方法

- 输入：`p514_chains.jsonl`（20 行）。
- 上游口径：`bads=[bad_of(s) for s in segs]`；`bad_counts=[len(b) for b in bads]`；`bad_detail=[b for b in bads if b]`（压缩只留非空段）；`n_bad=sum(len(b) for b in bads)`。
- 对账项：
  1. 非零段下标 `nz=[i for i,c in enumerate(counts) if c>0]`，逐段配对 `counts[nz[j]] == len(bd[j])`；
  2. entry 结构：每条须为 list、长度 2、首项 str、次项数值（int/float 且非 bool）、首项含 `=`；
  3. n_bad 双路径：`sum(counts) == sum(len(seg) for seg in bd) == n_bad`；
  4. 空 bd 段、结构异常条目、单段多 bad 段收集。
- 脚本：`tools/p865_bad_detail_segment_length.py`；读数：`p865_bad_detail_segment_length.json`。结构判定全代码侧，不引入上游复杂可选分组正则。

## 三、读数

### 3.1 汇总

| 对账项 | 结果 |
|---|---|
| 逐段条数配对一致 | **20/20** |
| entry 结构全绿 | **20/20** |
| n_bad 双路径一致 | **20/20** |
| entry 总数 | 4（含 `=` 算式 4） |
| 空 bd 段 | 0 |
| 结构异常条目 | 0 |
| 单段多 bad 段 | 0 |
| 异常清单 | 空 |

### 3.2 四道被标 entry 明细

| qid | 非零段下标 | entry |
|---|---|---|
| q4 | 2 | `['180+126 = 366', 306.0]` |
| q5 | 3 | `['160+330 = 694', 490.0]` |
| q12 | 2 | `['15+6 = 33', 21.0]` |
| q17 | 5 | `['28 + 56 = 104', 84.0]` |

每道仅 1 段、段内 1 条；`n_bad` 落盘值与 counts 求和、bd 内层求和三方相等。

### 3.3 口径边界

- 本轮只核 entry[1] 的类型是数值，**不复核算它与 x op y 是否真相等**；复算正确性方向由 848 收口（四道全为多操作数加法行首项截断假阳性），本轮不重判。
- `bad_detail` 仍是压缩列表：段内条数可与 counts 配对，但 bd 下标不能回指原句段（864 已记）。

## 四、判读

1. **再下一层字段一致性全绿**：逐段条数、entry 结构、n_bad 双路径彼此自洽，无段数错位、无结构畸形、无求和不符。
2. **内部一致性通过 ≠ 标注可靠**（PIT-1860 口径延续）：本轮只证明落盘字段彼此忠实，不证明被标步真是错步、未标步真是对步。
3. **未暴露新缺陷机制**：本样本 entry 总数仅 4，单段多 bad、空段、结构异常均为零观测；不新增 PIT。

## 五、边界与挂起

- n=20，v4 旧链；不覆盖算式复算正确性、围栏漏采方向、末值抽取缺陷（各册另记）。
- `ents` 熵值数值口径偏差按 PIT-1783 挂起，待 raw logits 回算后复核；本轮不核熵值。
- 历史 p514 不重跑；300 样本不开跑；退路触发条件未满足。

## 六、凭证

- 脚本：`tools/p865_bad_detail_segment_length.py`（py_compile 通过）；读数：`p865_bad_detail_segment_length.json`。
- 上游源码：`p514_run.py` 第 69–76 行（bads / counts / bd / n_bad 采集）。
