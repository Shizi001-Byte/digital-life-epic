# C_2359 甲六百零九 · 标注字段内部一致性静态对账 · first_err 与 counts 首个非零段一致 20/20 · 三套下标口径分列

## 一、起因

847 轮核过错误步标注的字段层一致性（复算一致、counts 长度差一、末值对照），但有一条字段指向链没单独对账：`first_err`（首个错误步下标）到底指的是哪套下标，它与 `bad_counts` 首个非零段、`bad_detail` 压缩列表、`ents` 序列、`n_bad` 求和是否彼此对齐。本轮在纯本地、不加载模型、不花 API 的前提下，复刻上游 `p514_run.py` 第 69–76 行的采集口径，对 20 道 v4 旧链做字段层内部一致性对账。

## 二、方法

- 输入：`p514_chains.jsonl`（20 行；keys: qid/n_tok/gen_s/n_steps/n_steps_line/ents/first_err/bad_counts/bad_detail/has_hash/n_bad/text）。
- 复刻上游口径：
  - `ep = split_by(...)` 为 PUNCT 句切段；`el = split_by(..., by_newline=True)` 为换行切段；
  - `bads = [bad_of(s) for s in segs]` 按句段对齐；
  - `first_err = next((i for i,b in enumerate(bads) if b), None)`；
  - `bad_counts = [len(b) for b in bads]`；`ents` 逐段算熵，长度 = `len(ep)`；
  - `bad_detail = [b for b in bads if b]`（压缩存储，只留非空段）；`n_bad = sum(len(b) for b in bads)`。
- 对账项：counts/ents 长度 vs `n_steps`；first_err 与 counts 首个非零段下标；bd 段数 vs counts 非零段数；n_bad vs counts 求和；counts 末尾余段是否全 0；是否存在单段多 bad 算式。
- 脚本：`tools/p864_label_field_audit.py`；读数：`p864_label_field_audit.json`。纯字段长度/下标对齐，代码侧判定，不引入上游复杂可选分组正则。

## 三、读数

### 3.1 长度口径

| 项 | 与 n_steps 差值 | 道数 |
|---|---|---|
| bad_counts 长度 | +1 | 20/20 |
| ents 长度 | 0 | 20/20 |

- counts 多出的一段是 `segs_of` 末尾余段（句切结束后剩下的残段）；该余段 bad 计数 **20/20 全 0**，未被误标。
- ents 只循环句段 `ep`，不覆盖末尾余段，故长度 = `n_steps`。

### 3.2 first_err 指向一致性

- first_err 与 counts 首个非零段下标一致：**20/20**；无被标步的 16 道 first_err=None 一致。
- 四道被标：q4 first=2 / nz=2；q5 first=3 / nz=3；q12 first=2 / nz=2；q17 first=5 / nz=5。

### 3.3 其余对账

- bad_detail 段数 = counts 非零段数：**20/20**（bd 压缩存储，只留非空段，不能按下标回指句段）。
- n_bad = counts 求和：**20/20**。
- 单段多 bad 算式：**0**（本样本每段至多一条算式）。

### 3.4 三套下标不可互引

`first_err` 是 PUNCT 句段下标；`n_steps_line` 是换行段数；两者切分口径不同。四道被标的对照：

| qid | first_err（句段下标） | n_steps_line（换行段数） |
|---|---|---|
| q4 | 2 | 4 |
| q5 | 3 | 4 |
| q12 | 2 | 5 |
| q17 | 5 | 7 |

跨口径引用时，不能把 first_err 当换行步号用，反之亦然。

## 四、判读

1. **字段层内部一致性全绿**：first_err 指向、counts/ents/bd 长度口径、n_bad 求和彼此对齐，无悬空下标、无长度错位、无求和不符。
2. **内部一致性通过 ≠ 标注可靠**（PIT-1860 口径延续）：本轮只证明「落盘字段彼此自洽」，不证明被标步真是错步、未标步真是对步。四道被标的多操作数加法行首项截断假阳性根因已在 848 收口（EQ 二元正则截断），本轮不重判算式对错。
3. **bd 是压缩列表**：重建下游工具时若想按步号回查 bad_detail，必须先回到 bads 全量结构，不能用 bd 下标直接定位句段。

## 五、边界与挂起

- n=20，v4 旧链；本对账不覆盖算式复算正确性、围栏漏采方向（845/849 另册）、末值抽取缺陷（851/852/855 另册）。
- `ents` 熵值本身的口径偏差（ent~dl 符号、绝对值）按 PIT-1783 挂起，待 raw logits 回算后复核；本轮只核长度对齐，不核熵值数值。
- 历史 p514 不重跑；300 样本不开跑；退路触发条件未满足。

## 六、凭证

- 脚本：`tools/p864_label_field_audit.py`（py_compile 通过）；读数：`p864_label_field_audit.json`。
- 上游源码：`p514_run.py` 第 69–76 行（bads / first / counts / ents / bd / n_bad 采集）。
