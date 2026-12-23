# C_2437 甲九百九十七_口径落地先在 tokenize 层打回验，再上真实 eval

> 轮次：942　主线：卦象引擎 V2 / B 命题　层级：工作认知（本地 7B，tokenize 层，未 eval，未花 API）
> 台账：p942_end_side_check.json（md5 dcd071ea0c44bf44e10482821daa49f3）；脚本 p942_collect_rawlogit_topk.py / p942_end_side_check.py

## 一句话结论
941 把末位偏片根因查清是边界口径取错，942 把解法落地到生产脚本副本，并用「真值字符归属 vs 新旧口径」对照表在 tokenize 层打回验：三题 rhs 17 锚点、line_end 40 锚点，新口径 end=right **0 mismatch**；旧口径 end=left 残留 rhs 7、line_end 30 偏移；起点 right 三题全对齐。口径闸过了，才谈得上真实 eval。

## 做了什么
- 生产脚本 fork 937 为 p942 副本，两处 end 侧同改：rhs_end `tok_for(end_char,"left")`→`"right"`；line_end `tok_for(le,"left")`→`"right"`；起点保持 `side=right`。
- 核验脚本只 tokenize/detokenize（logits_all=False），逐字符还原 piece 区间 [lo,hi)，真值归属 own_tok 为基准，对比新口径 right、旧口径 left。

## 读数（三题）
| 题 | n_ids | scores 矩阵 | rhs 锚点 | rhs 新/旧 mm | line_end 锚点 | le 新/旧 mm | 起点 mm |
|----|------|-----------|--------|------------|-------------|-----------|--------|
| q2 | 466 | 270.3MB | 2 | 0 / 2 | 15 | 0 / 15 | 0 |
| q6 | 283 | 164.2MB | 1 | 0 / 1 | 8 | 0 / 8 | 0 |
| q16 | 601 | 348.6MB | 4 | 0 / 4 | 8 | 0 / 7 | 0 |

- replay 三题全 True（piece 拼接无损）；rhs 新口径末位 piece 全落回正确字符（80→`0`、7.5→`5`、20.00→`0`…）。
- line_end 新口径落点是标点/换行片：`.\n\n`、`:\n`、`]\n\n`、`.\n`；旧口径偏到前一片叙述词或符号。

## 两个结构性观察（不改本轮结论，供后续定位）
1. **line_end 步末不是数字**：叙述行的行末 token 是句号/换行/方括号，不是算式值；把 line_end 当「步末判决锚点」时，它的分布形态和 rhs_end 不是一类东西。
2. **rhs_end 末位是低信息位**：承接 939/940，等式右值末位这一步模型几乎不犹豫（top1_p≈1.0、ent≈0）。不确定性更可能落在段间组合、叙述转折、口径切换处，而不是末位数字本身。

## 方法论沉淀
- **根因查清 ≠ 改完就对**：先在便宜的 tokenize 层用真值归属表把新口径打回验（0 mismatch 才放行），再上 7B eval、再谈 logits 判别力。顺序反了，错误会被一层 eval 成本盖住，很难回溯。
- **边界口径要两侧同改**：end=right 不仅 rhs_end 要改，line_end 同一函数同一口径也得改；只改一处会留下另一半偏移。
- **锚点分类先于读数**：rhs_end（数字末位）与 line_end（标点换行）是两类锚点，统计特征不能混在一把尺子下看。

## 边界与遗留
- 仅 3 题 17 rhs / 40 line_end；规律基于 Qwen2-7B 自带词表，换模型须重核；只在 tokenize 层复核，未回算真实 logits。
- q16 601 tok / scores 348.6MB，真实 eval 峰值未实测（对照 940 实测：198→7332.7MB、283→7350.7MB、466→7318.5MB，available≈7340）；跑 q16 冒烟前须先实测内存峰值，必要时分题串行释放。
- 判别力结论待扩样后按 MI / AUROC / 配对 McNemar 对照基线再下；本轮不下命题成立或证伪的判断。
- 历史落盘 json 不重跑；p937 基线保留不动。
