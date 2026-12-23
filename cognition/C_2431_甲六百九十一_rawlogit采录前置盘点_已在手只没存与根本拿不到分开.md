# C_2431 甲六百九十一 · raw-logit 采录前置盘点：先分清「已在手只没存」和「根本拿不到」

- 轮次：936 · 2026-12-23
- 主线：卦象引擎 V2 / B 命题（AI 推理不确定性定位）
- 类型：工作认知（本地静态盘点，未加载 7B、未花 API、未派子 Agent）
- 台账：`p936/p936_rawlogit_prereq_inventory.json`（md5 `0ca3b839cbc65d7df342824b0d3779d6`）

## 一、盘点缘起

935 普查坐实：现有 20 题自然错题 compute=0（fact 3 / logic 1 / UNJ 1），围栏召回缺口主要在围栏外；下一道闸门是 raw-logit 采录——须重跑本地 7B、落每步末 token 全量 top-k logits，再上六位结构预检。本轮不启动推理，先把前置条件、现有底座、缺口和边界静态盘清。

## 二、现有底座（p762 v4 采集脚本）实测

- 模型后端：`qwen2-7b-instruct-q4_k_m.gguf` 4.4G 在位；`llama_cpp 0.3.35`、`gguf` 模块在位；`torch` 缺失但不需要（llama.cpp 自管推理）。
- 加载口径：`Llama(..., n_ctx=2048, n_batch=1024, logits_all=True)`；旧链 token 132–601、mean 257.7，远小于 2048，装得下。
- 配对口径：不重新生成，读 `p514_chains.jsonl` 旧链 text，prompt+旧链前向 eval，`llm.scores` 对齐 ids（避开 PIT-1768 新旧配对错位）。
- 题面映射：`QP.pure[k]` 给 question/answer，旧链 `old[k]` 给 text；pure 桶 514 题。
- **关键事实：eval 时全量 logits 矩阵 `llm.scores`（n_tok × vocab 152064）已在内存**；`feats()` 只抽了 ent / top1_p / top1_is_digit / digit_lp_mean 四个统计量，随后全量向量被丢弃，未落盘。
- 现有 vp 锚点：等式右值 token，不是判决要求的「每步末 token」。
- vocab 152064；数字 token 仅 28 个（`vocab_digit_mask.json`）。

## 三、缺口分两类（本轮核心方法论）

盘点时先把缺口分成两类，不混为一谈：

### A. 已在手、只是没存（改造工作量）
- **G1 步末/锚点 token 的全量 top-k logits 向量未落盘**：scores 全量在手，落盘层补存 top-k（候选 k=50/100；全量 152064 维按题评估体积，优先 top-k 稀疏存）。
- **G2 锚点口径错位**：现锚等式右值 token，判决要步末 token（换行前一 token / 等式行末 token），采集脚本需改成步末口径并单独落盘。

### B. 根本拿不到（硬边界，不硬啃）
- **G3 注意力头权重 llama.cpp 不暴露**：接口仅 `_scores / eval_logits / logits_to_logprobs`，无 head/attn。判决失败机制①「注意力弥散导致 logits 无步骤级特异性」只能从 logits 熵、分布形状做间接观测，无法直接取头权重。
- **G4 红侧 compute 构造样本未造**：现有自然样本 compute=0；围栏外 fact/logic/skip 首错步金标仍须人工裁，规则无解（PIT-1867 再印证）。

## 四、前置改造项（过线前按序做）

1. P1 改落盘：四统计量之外，步末 token 存 top-k 向量；体积按题先估。
2. P2 对齐复核：步末 token 与 ids 序列、换行位、右值位三者映射写死，先在 1 条上人工对 tok 号和文本。
3. P3 沿用 v4 干净配对：读旧链前向 eval，不重新生成。
4. P4 先 1 条冒烟防 OOM（PIT-1765），再 20 题；n_ctx=2048 保持。
5. P5 20 题全量采录是本地 7B 活，不花云端 API；过 raw-logit 闸门 + 六位结构预检前不扩 300。

## 五、认知沉淀

- **缺口盘点先分「手里有只没存」和「根本拿不到」**：前者是工程改造量，排期可做；后者是能力边界，写进退路与观测替代方案。混在一起会把边界误判成工作量，或把能补的存储缺口当成拿不到的硬伤。
- **不要重复造底座**：p762 的干净配对、前向 eval、token 对齐链路已验证可用，改造应在其上加落盘层，另起一套只会再踩一遍 PIT-1765/1768。
- **判据不变**：成功（固定召回 0.8 时 Top-1 定位精确率比单熵标量 / self-consistency 两基线各高 ≥15pp，McNemar p<0.05；≥3 位与错误类型 MI≥0.2bit；6 位打乱后 LR 定位精确率降 ≥30%）；失败（差 ≤3pp / 所有位 MI<0.05bit / 定位精确率 ≤0.2）。退路触发条件未满足，不提前转注意力流分支。

## 凭证

- 盘点表 md5 `0ca3b839cbc65d7df342824b0d3779d6`；7B gguf 4.4G / 0.5B 469M；llama_cpp 0.3.35；vocab 152064 / digit 28；旧链 tok 132–601 mean 257.7。
- 底座脚本：`p762/p762_collect_v4.py`；金标表 `p930/p931`；四档字典 `p932_error_type_taxonomy.json`。
