# C_2339 甲五百八十九：两载体 model_final 取值路径对账；BAD/OK 翻转对应路径分叉

## 起因
843 末行金标落点四态分层只在 p761（v3 口径）单侧做了落点分层；读数里 q14/q19 是 B 态（末行有 gf、mf 链内不出现），但摘要台账记着这两题 v4_label=OK、label=BAD，存在标签翻转。本轮补一层双侧对照：把 p761（v3 新采样口径）与 p762（v4 旧链重放 replay=True）的 `model_final / method / vp 命中 / 链文本命中` 逐题并排，定位翻转题的取值路径分叉落在哪一层。纯本地静态，不调 API、不加载模型。

## 方法
读 p514 v4 旧链 `text`、p761 与 p762 各自的 `model_final / gold_final / model_final_method / label / v4_label / vp`：
- 宽松字符类 `[\d,./-]+` 只抓串；分数 `a/b` 单独标，负数/小数/分数解析放代码侧（规避 PIT-1852 正则规范化）。
- `mf_in_vp`：mf 容差 1e-6 命中 vp 成员 value 集合，记命中序号；`mf_in_chain`：mf 命中 v4 旧链文本数字集合。
- 路径三档：`vp_hit`（命中 vp 成员）/ `chain_only`（不在 vp 但在链文本）/ `neither`（都不在，兜底/清洗造值；mf 为 None 单列 `none`）。
- 对账字段：`mf_equal`、`method_equal`、`path_same`、`label_pair`（p761.label vs p762.v4_label）。

脚本 `tools/p844_two_carrier_mf_path.py`，读数 `p844_two_carrier_mf_path.json`。

## 读数（20 题）
- **mf 一致 18 题，不一致仅 q14、q19**；路径分叉与 mf 分叉完全重合，`path_diff_qids = mf_diff_qids = [14,19]`。
- **路径计数**：A(p761) vp_hit 12 / chain_only 4 / neither 3 / none 1；B(p762) vp_hit 14 / chain_only 4 / neither 1 / none 1。两载体路径差全集中在 q14/q19：A 侧两题 neither，B 侧两题 vp_hit。
- **q14**：A mf=0.0 / method=last-line / neither（vp 195/160/30 都不是 0）；B mf=2.0 / method=marked / vp_hit（vp 末成员 2.0）。
- **q19**：A mf=15.0 / method=marked / neither（vp 840/14/126/756/1596 都不是 15，链文本正则也无 15）；B mf=1596.0 / method=last-line / vp_hit（vp 末成员 1596）。
- **method 不一致 4 题**：q14/q19（伴随 mf 分叉）；q16/q18（mf 一致、path 相同 vp_hit，仅 method 标签互换 last-line↔marked）。
  - q16 末值 20 链文本出现 8 次（题干初始量、中间量、L5–L8 退化复读 answer 句都有），多现，两条清洗路径都能命中；
  - q18 末值 800 链文本只出现 1 次（L6 等式右值），单现仍互换 → method 抖动与候选是否多现无关，纯清洗顺序抖动。
- **chain_only 四题 q6/q7/q8/q9**，两载体 mf、method、path 完全一致。
- **label_pair**：OK/OK 13、BAD/BAD 4、UNJ/BAD 1（q11）、BAD/OK 2（q14/q19）。q11 两载体 mf 同为 None，属分数形态尺子缺口，不是 mf 取值分叉。

## 机制判读
1. **BAD/OK 标签翻转不是标签尺子偏置，是两载体 mf 取值路径不同**：一侧走兜底/清洗造值（neither），另一侧取到 vp 末成员（vp_hit）。对账必须双载体同口径并排比 mf / method / path；单载体上看到的对错标签，背后可能是路径分叉，不能直接当模型推理对错证据。
2. **method 标签是清洗路径标签（PIT-1854 补强）**：值一致、路径相同下 method 仍可互换；单现候选也互换。method 标签随清洗顺序抖动，不携带抽取对错信息，不能单独作抽取漂移证据。
3. **两类缺口分开记**：q11 是分数形态尺子提取缺口（mf=None，`155/18` 未被解析）；q14/q19 是取值路径分叉。解法不同，不能并成同一类抽取缺陷。
4. **证据力边界**：v3 正文未回存，p761 侧链文本不可观测，`mf_in_chain` 两载体共用同一条 v4 旧链；n=20 只记现象台账，不升格为规则结论；q19 A 侧 15 的具体造值分支挂起（841 已记 method_jitter，正文回存前不可观测）。

## 边界与挂起
- v3 正文回存后复跑双侧路径对账，核对 A 侧 neither 题在 v3 链文本里是否真有值。
- 分数形态尺子补提取（q11 `155/18`）、代码块残留样本单列规则仍挂起。
- q14/q19 哪端取值正确待第二权重对照；raw logits 落盘、28 拆并 + 5 fork 归因、四道锚洞机制不变；退路触发条件未满足，300 样本不开跑。
