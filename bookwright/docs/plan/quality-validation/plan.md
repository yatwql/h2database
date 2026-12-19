# 人工双盲评分与 LLM 稳定性验收（plan-119）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**人工双盲评分与 LLM 稳定性验收**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：进行中**（已落地：plan-119 两次同代码独立完整 `--generate llm` 受控构建与两名独立盲评者 A/B 逐维评分；**盲评未通过**：两名评审者均远低于 80 阈值，暴露大量事实/图表/引用/样板缺陷；plan-125 整改后已完成两次同代码完整 LLM 受控复跑（A 10/11 门禁、B 11/11 门禁）并备好新匿名盲评包，第二次双盲复评仍低于 80；plan-126 整改后已完成两次完整 LLM 受控复跑（两次均 11/12 门禁、失败门禁不同）与新盲评包 `data/tmp/plan126-blind/`；plan-127 整改后已完成两次完整 LLM 受控复跑（两次均 11/12，判定门禁 11/11，但 `longform_rounds` 因机制坐标不在 `anchors` 白名单致 6/6 长文草稿拒收、0 评审）与新盲评包 `data/tmp/plan127-blind/`，仍待两名独立盲评者复评（待 blind re-score），未标完成。）

## 现状

缺少独立双盲人工评分（内部自评 78/100 低于 80 阈值）与第二次同代码完整 LLM 复跑稳定性对照；可读性读数（平均句长、超长行、术语 0）未纳入最终验收。

2026-12-19 北京时间完成两次同代码独立完整 LLM 受控构建（当前工具链 v0.10-dev，默认 provider 路由 `deepseek-main`，两次均未触发 fallback、未使用请求补丁或兜底长文）。临时脚手架书运行后已清理，手稿与原始长文/用量/账本保留在 `data/tmp/`，完整基准报告在 `data/tmp/benchmarks/`：

- 命令（两次相同，仅 `--slug`/`--out` 不同）：
  `core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan119-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan119-llm-a|b.json`
- 源快照：`books/boltdb-source-code-analysis/srcref/boltdb__bolt`（提交 `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`，只读）
- 运行 A：报告 `data/tmp/benchmarks/plan119-llm-a.json`（11:07:31 北京时间完成）；原始长文 `plan119-llm-a-longform.json`、用量 `plan119-llm-a-usage.jsonl`、生成账本 `plan119-llm-a-ledger.jsonl`（同目录）
- 运行 B：报告 `data/tmp/benchmarks/plan119-llm-b.json`（11:12:05 北京时间完成）；原始长文/用量/账本同名 `-b`
- 手稿副本：`data/tmp/plan119-book-a/`、`data/tmp/plan119-book-b/`（各含 `manuscript/` 与 `book.toml`）
- 盲评包（评审者用）：`data/tmp/plan119-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`）；A/B 与运行编号的对应只存于 `data/tmp/plan119-blind-mapping.json`（不在包内）

## 两次 LLM 复跑读数对照

| 指标 | A（`plan119-llm-a`） | B（`plan119-llm-b`） | 判定 |
| --- | --- | --- | --- |
| 章节 | 5/5 | 5/5 | 一致 |
| 非空行（总行；叙述/代码） | 2,213（2,985；1,390/483） | 2,235（3,007；1,412/483） | 章均 442.6/447.0；Δ22 行 |
| 小节 / 图 / 表（表行） | 134 / 18 / 37（205） | 134 / 18 / 37（205） | 一致 |
| 源码坐标 / 符号 | 663 / 74 | 657 / 73 | 基本一致 |
| 覆盖（包/单元/API） | 100.0%（2/26/90） | 100.0%（2/26/90） | 无缺口 |
| `book_score` | 100.0/100 | 100.0/100 | 波动 0（≤5） |
| 基准门禁 | 11/11 通过 | 11/11 通过 | 无新硬门禁失败 |
| 生成 LLM 行 / token（入/出） | 79 / 87,953（39,696/48,257） | 79 / 73,203（26,275/46,928） | 场景与调用数一致 |
| 费用（CNY） | ¥1.65234 | ¥1.519308 | 均在声明预算内 |
| 总耗时（准备 + 门禁） | 279.72s（279.117 + 0.486） | 262.972s（262.356 + 0.496） | 均约 4.5 分钟 |
| 生成草稿接受 | 71/78（仅 `section` 22/29，7 次契约拒收回退） | 71/78（仅 `section` 22/29，7 次契约拒收回退） | 其余任务全接受 |
| 自动长文 | 6 任务 / 24 调用 / 0 errors / 0 rejected / 0 repairs | 6 任务 / 24 调用 / 0 errors / 0 rejected / 0 repairs | 6/6 接受且来源 llm |
| 长文 findings | 94（architecture 50、flows 44；reader 34、technical 36、structure 24） | 79（architecture 31、flows 48；reader 37、technical 25、structure 17） | 均 0 errors |
| `failures` / `gaps` | `[]` / `longform: 94 findings, 0 errors` | `[]` / `longform: 79 findings, 0 errors` | 无失败 |

两次 LLM 用量全部由默认路由 `deepseek-main` 提供（79/79 行，模型 `deepseek-v4-flash`；场景 `chapter-draft` 56、`review` 18、`summary` 5），无失败行或估算失败行；默认 provider 路由无需配置修正，备用路由未参与本次实验。运行前的 `llm-ask --scenario summary` 小探针返回正文并记账成功。

## 质量与可读性读数（`metrics.quality`）

| 指标 | A | B | 状态 |
| --- | --- | --- | --- |
| 平均句长（字） | 32.1 | 32.3 | 接近 good 锚点 28，均低于 45 |
| 超长行（>160 字） | 2 | 1 | `problems` 无 |
| 重复句（数/比） | 5 / 0.4% | 5 / 0.4% | 稳定 |
| 术语（最少/总计/章均） | 6 / 36 / 7.2 | 6 / 36 / 7.2 | 术语表非空 |
| 练习最少/总计 | 4 / 20 | 4 / 20 | 每章 4 题 |
| 章长（最小–最大/均） | 398–517 / 442.6 | 409–511 / 447.0 | 均衡 |
| 坐标最少/总计 | 97 / 663 | 92 / 657 | 每章充足 |
| `book_quality` problems | 0 | 0 | 无质量缺口 |

## 自动验收与待人工项

- **自动部分已通过**：两次同代码 LLM 复跑 `book_score` 波动 0（≤5）；无新硬门禁失败（11/11，含 `source_refs`、`source_coverage`、`book_score`、`longform_rounds`）；自动长文无需请求补丁或兜底（6/6 接受、0 rejected/repairs/errors）；质量/可读性读数两次一致且 `problems` 为 0。`section` 生成契约在两次中均有 7/29 拒收回退确定性文案，属既有生成契约行为、两次一致，非长文兜底，记录待评审者结合正文核对。
- **盲评包已备好、评分待做**：`data/tmp/plan119-blind/` 含匿名 `packet-a`/`packet-b`（仅正文章节、`back/glossary.md`、`back/index.md`，不含报告/门禁/历史评分/运行标签）、`scores-template.md` 空白评分表与 `README.md`（指向 `docs/managements/benchmark-rubric.md` 与源码树）。需两名独立评审者分别按 §2 维度逐维 0–5 打分并写证据位置；成本与耗时维度由协调者按 A ¥1.65234/279.72s、B ¥1.519308/262.972s 另表合并；同维度差 >1 分由第三名复核。
- **通过门槛待判**：两名评审者均分总分 ≥80、任一维度均分 ≥2、架构准确性与覆盖均分 ≥3、样板与占位率均分 ≥3；汇总后回填本文与 `docs/plan/quality-benchmark/plan.md`，再决定通过/有条件通过并更新 `plan-119` 状态（当前保持进行中，不提前标完成）。


## 双盲人工评分结果（2026-12-19 北京时间，两名独立盲评者）

两本匿名书稿 A/B 由两名互不可见的独立评审者仅依据 `benchmark-rubric.md`、盲评包与只读源码树评分；成本维 N/A 由协调者另表合并。结果：

| 评审者 | Packet A（七维加权/95，折算100） | Packet B（七维加权/95，折算100） | 加权总分 | 通过判定 |
| --- | --- | --- | --- | --- |
| Reviewer 1 | 41.0 / 95（43.2/100） | 41.0 / 95（43.2/100） | 41.0/95 远低于 80 | **不通过** |
| Reviewer 2 | 47.0 / 95（49.5/100） | 47.0 / 95（49.5/100） | 47.0/95 远低于 80 | **不通过** |

逐维问题（两名评审一致/互证，均命中 §2.1 硬门槛）：架构准确性 2/5（包行数各章 656/837/774/932 与 4,953 矛盾、根包 26 vs 实际 23 文件、`被依赖 0 处` 与图 1-4 `cmd/bolt ──▶ bolt` 矛盾、`Info`/`panicked`/`CompactCommand`/`BenchResults`/`batch` 等处 LLM 虚构机制）；覆盖 2–3/5（B+树 split/spill/rebalance、Tx.Commit/write、freelist、Cursor.search、DB.mmap 等核心流程无成体系讲解，调用路径多为 1 跳/中断）；图示 2/5（图框文件行数取单元跨度之和而非真实文件行数，空壳关系图，图注指向缺失表项）；引用 3/5（表格坐标可解析，但 LLM 正文大量把方法名挂在类型定义行/错配到另一方法）；深度 2–3/5（套话与重复段落稀释，多处长文在句中截断，头牌类型漏讲）；可读性 2/5（句首错断、重复模板句、模板占位“职责一句话”）；样板/占位 2/5（`back/index.md` 空壳、`glossary.md` 仅 11–13 条且缺核心术语、常见误区/深读要点/本章视角/练习/检查清单逐章逐字重复，`main_test.go` 357 行计入 `cmd/bolt` 源码规模/测试污染）。

判定：plan-119 的自动稳定性与门禁部分通过（两次 `book_score` 100/100、11/11 门禁、长文 0 errors、句长/术语/重复读数达标），但**人工双盲硬门槛未通过（总分远低于 80、架构/覆盖/样板等维度低于门槛）**，因此 plan-119 保持 `进行中`，不得标已完成；缺陷转入 `plan-125` 整改后重新盲评。

## plan-125 整改后复评状态（2026-12-19 北京时间）

两名盲评者 A/B 指出的生成事实/图示/引用/样板缺陷已按 `plan-125` 逐项整改并留回归测试：源码规模排除测试文件并统一真实包/文件行数（boltdb `bolt` 23 文件/4,564 行、`cmd/bolt` 1 文件/1,741 行，测试 10 文件/6,155 行单列）、全局项目包依赖图计算角色与反向依赖（`cmd/bolt` 入口层依赖 `bolt`，标准库单列）、方法定义行锚点与完整方法摘录、LLM 契约拒绝未知标识符/未闭合片段/缺节选、索引与中文术语表补全、类型/函数/常量分表；boltdb 确定性重生成后 `structure` 51/51、索引层级 163 主/92 子/43 参见与 `index_xrefs` 0 issues、`source_refs` 586/586、`book_score` 100、`book_quality` problems 0。四语料确定性 r9 基准（`plan125-r9-{boltdb,c,rust,retype}.json`）覆盖 100%、门禁 10/10、`book_score` 100。**复评尚未执行**：plan-125 整改后两次完整 LLM 构建已完成（见下节），仍待两名独立盲评者按 `benchmark-rubric.md` 对匿名书稿重新评分（≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3），通过前本计划保持进行中。

## plan-125 整改后两次 LLM 复跑读数（2026-12-19 北京时间）

用当前工作树（plan-125 整改）按 plan-119 同一命令连续执行两次独立完整 `--generate llm` 受控构建（仅 `--slug`/`--out` 不同；源快照同 `boltdb__bolt` commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`；默认路由 `deepseek-main`，两次均 0 失败行、无 fallback/请求补丁/兜底长文；临时脚手架运行后清理）：

- 命令：`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan125-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan125-llm-a|b.json`
- 报告/原始数据：`data/tmp/benchmarks/plan125-llm-{a,b}.json`、`plan125-llm-{a,b}-{longform.json,usage.jsonl,ledger.jsonl}`；汇总 `data/tmp/plan125-{a,b}-{summary,key,quality}.json`
- 手稿副本：`data/tmp/plan125-book-a/`、`data/tmp/plan125-book-b/`（各含 `manuscript/` 与 `book.toml`）
- 盲评包：`data/tmp/plan125-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`，仅正文章节 + `back/glossary.md` + `back/index.md`，不含报告/门禁/映射/评分）；映射只存于 `data/tmp/plan125-blind-mapping.json`

| 指标 | A（`plan125-llm-a`） | B（`plan125-llm-b`） | 判定 |
| --- | --- | --- | --- |
| 章节 | 5/5 | 5/5 | 一致 |
| 非空行（总行；叙述/代码） | 2,037（2,816；1,177/527） | 2,054（2,836；1,194/527） | 章均 407.4/410.8；Δ17 行 |
| 小节 / 图 / 表（表行） | 129 / 18 / 39（206） | 129 / 18 / 39（206） | 一致 |
| 源码坐标 / 符号 | 678 / 74 | 700 / 75 | 基本一致（Δ22 坐标、Δ1 符号） |
| 覆盖（包/单元/API） | 100.0%（2/26/90） | 100.0%（2/26/90） | 无缺口 |
| `book_score` | 100.0/100 | 100.0/100 | 波动 0（≤5） |
| 基准门禁 | 10/11 通过（`longform_rounds` 退出 1） | 11/11 通过 | B 全过；A 1 个长文 flows 草稿被契约误拒 |
| 生成 LLM 行 / token（入/出） | 72 / 78,002（51,952/26,050） | 75 / 51,206（22,155/29,051） | 调用场景一致（chapter-draft 52、summary 5，review 15/18） |
| 费用（CNY） | ¥1.108679 | ¥0.982349 | 均在声明预算内 |
| 总耗时（准备 + 门禁） | 145.896s（145.31 + 0.472） | 151.516s（150.935 + 0.464） | 均约 2.5 分钟 |
| 生成草稿接受（含 review 行） | 57/71（`section` 16/25；architecture 6/8、flows 6/8、tradeoffs 4/5、lead/summary/review 全接受） | 64/74（`section` 17/25；architecture 8/8、flows 7/8、tradeoffs 4/5、lead/summary/review 全接受） | 契约更严后拒收增多且两次不一致 |
| 自动长文 | 6 任务 / 21 调用 / 48 findings / 1 error / 5 accepted / 1 rejected | 6 任务 / 24 调用 / 69 findings / 0 errors / 6 accepted / 0 rejected | A 非全通过、B 全通过 |
| 长文 findings 分布 | architecture 34、flows 14；reader 34、structure 10、technical 4 | architecture 30、flows 39；reader 34、structure 15、technical 20 | 均 0 repairs/dropped |
| `failures` / `gaps` | `longform_rounds`（`identifiers absent from facts/excerpts: freelist.pending`）/ 含该失败与 48 findings | `[]` / `longform: 69 findings, 0 errors` | A 1 项失败待修 |

两次用量全部由默认路由 `deepseek-main`（模型 `deepseek-v4-flash`，72/75 行）提供，0 失败行或估算失败行。`metrics.quality`：平均句长 39.2/39.8、超长行 1/0、重复句 10（1.3%）/9（1.1%）、术语最少/总计 28/199 与 25/202、练习 20/20、章长 332–489（均 407.4）/331–493（均 410.8）、坐标最少 113/106、`book_quality` problems 0/0。

与 plan-119 对照及盲评缺陷复核：`book_score` 均 100、覆盖均 100%（2/26/90），结构 5 章/129 小节/18 图/39 表保持稳定；相比 plan-119（2,213/2,235 非空行、134 小节、37 表、663/657 坐标、术语 6/36、句长 32.1/32.3、重复句 0.4%）本节与索引/术语显著充实（术语 25–28/199–202，句长与重复比略升）。盲评 8 类缺陷的可见证据：包/文件行数统一为 24 生产文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741；旧错值 656/837/774/932/4,953 与 26 文件均 0 处）；正文 0 处 `testing`/`_test.go`/`main_test` 污染且 `book_score` 污染项 15/15；依赖方向一致（`bolt` 基础层被 `cmd/bolt` 依赖 1 处、`cmd/bolt` 入口层依赖 `bolt`，无错误 `被依赖 0 处`）；方法锚点可核（如 `DB.Begin` db.go:459、`DB.Update` db.go:581、`BenchResults.ReadOpDuration` main.go:1319、`PageCommand.Run` main.go:433；`source_refs` 636/636 与 658/658 全有效）；`职责一句话` 0 处、占位门禁 0/0；索引 A/B 相同 160 主/92 子/41 参见且 `index_xrefs` 0 issues，术语表 134/131 条（plan-119 为 11/12 条、索引空壳）；公开入口计数 17+14+20+7+32=90 与覆盖 API 90 一致。

仍存问题（待复评与后续修复）：① A 的 `longform_rounds` 因 ch-3 flows 草稿使用真实字段 `freelist.pending` 被契约判未知而失败（生成阶段也有 `Tx.Commit`、`sort.Interface`、`flag.FlagSet`、`BenchCommand.Run` 等真实标识符被拒），两次门禁 10/11 与 11/11 不一致；② 确定性摘要仍残留词中截断（如 `databas…`、`alloca…`、`… been …。`）与 10 处 `：—` 职责占位；③ 句长/重复比相对 plan-119 上升，A/B token 与费用差异较大；④ 两名独立盲评者尚未复评。

## 二次双盲复评结果（plan-125 修复后，2026-12-19 北京时间）

同一协议下两名新的独立盲评者复评 `data/tmp/plan125-blind/` A/B 书稿：

| 评审者 | Packet A（七维加权/95，折算100） | Packet B（七维加权/95，折算100） | 结论 |
| --- | --- | --- | --- |
| Reviewer 1 | 63/95（66.3/100） | 70/95（73.7/100） | 低于 80，不通过 |
| Reviewer 2 | 51/95（53.7/100） | 56/95（58.9/100） | 低于 80，不通过 |

相对首轮（41/47 分）有提升但仍未通过：架构/覆盖约 2–3 分（外部依赖数写成 8 而源码 bolt 15+/cmd/bolt 17；`未记录生产调用路径/类型边` 与同章路径表矛盾；`node.split/spill/rebalance`、`Tx.Commit` 写路径、`meta.write`、freelist/Cursor 核心机制无长文；单包按体量拆 4 章而非职责域）；图/表存在截断图例、空信息图（图 3-2/5-2）、排序/排名与数据不符、未导出方法计公开入口、跨章引用硬编码 §2/§3.3.1、检查清单“5 条”实列 3–4 条且空项、常见误区半句、`back/index.md` 重复条目、`glossary.md` 24 vs 32 公开入口矛盾；长文 15 块中 A 4 块/B 2 块退化为通用模板或句中截断，且 Stats.Sub/Open/PageCommand/Tx/freelist 等存在事实错误。两次复评结果均低于 80 门槛，plan-119/125 保持进行中，新增 `plan-126` 整改这些复评缺陷后再盲评。

## 三次盲评结果（plan-126 整改后，2026-12-19 北京时间）

两名新的独立盲评者复评 `data/tmp/plan126-blind/` A/B（报告 `data/tmp/benchmarks/plan126-llm-{a,b}.json`）：

| 评审者 | Packet A | Packet B | 结论 |
| --- | --- | --- | --- |
| Reviewer 1 | 64/95（67.4/100） | 64/95（67.4/100） | 低于 80，不通过 |
| Reviewer 2 | 64/95（67.4/100） | 64/95（67.4/100） | 低于 80，不通过 |

相对二轮（63/70、51/56）继续提升但未达 80：各维单维下限已满足（无 <2，架构 4、覆盖 3、样板 3），主因是算法/状态机深度不足（freelist pending/release/rollback、node split/rebalance/spill、DB.mmap 增长、inline bucket 规则仅点名未展开）、模板句/重复块仍偏高、ch-1 Open 失败分支“全部 close”等残留事实错误与 B 的 ch-5 错误/断引用；还有 A `longform_rounds` 拒收真实符号 `DB.Begin`（1 error）与 B `book_consistency` 将模板句“共同构成”判 boilerplate（各 11/12 门禁）、生成草稿拒收 18/78 与 9/81、表格/引文中词截断与空标题等。plan-119/125/126 均保持进行中；新增 `plan-127` 继续整改后再盲评。

## 动作

按 benchmark-rubric 组织两名独立盲评者对当前 boltdb LLM 生成书评分并记录；用当前工具链再跑一次完整 --generate llm 复跑对比分数/费用/时长/门禁与长文接受率；补记读数与失败项。

已完成：plan-119 两次独立完整 `--generate llm` 复跑、读数对比、盲评包与两名独立评审者 A/B 逐维盲评（未达 §2.1 门槛）；plan-125 整改后再次完成两次完整 `--generate llm` 复跑（A/B 报告 `plan125-llm-{a,b}.json`）、缺陷复核与匿名盲评包 `data/tmp/plan125-blind/`；plan-126 整改后完成两次完整 `--generate llm` 复跑（A/B 报告 `plan126-llm-{a,b}.json`）与匿名盲评包 `data/tmp/plan126-blind/`；plan-127 整改后完成两次完整 `--generate llm` 复跑（A/B 报告 `plan127-llm-{a,b}.json`）与匿名盲评包 `data/tmp/plan127-blind/`。仍开：两名独立盲评者对匿名书稿复评 ≥80（待 blind re-score）；修复 plan-127 机制坐标未入 `anchors` 白名单导致的长文 6/6 拒收回归并重跑长文、ch2–5 空依赖列表与生成契约残余误拒；plan-126 的 A 长文契约误拒、B 一致性模板句、截断与占位已由 plan-127 复跑确认修复或不再出现。

## 验收

两次同代码 LLM 复跑总分波动 ≤5、无新硬门禁失败、自动长文无需兜底、两位盲评者总分 ≥80 且无维度 <2、架构/覆盖 ≥3；记录报告路径与证据。

plan-119 自动部分已满足（`book_score` 100.0/100.0、门禁 11/11、长文 0 errors/0 rejected/0 repairs）；plan-125 复跑 `book_score` 仍 100.0/100.0、覆盖 100%，B 门禁 11/11、长文 0 errors，A 门禁 10/11（1 个长文草稿契约误拒），自动稳定性未全部满足；plan-126 复跑 `book_score` 100.0/100.0、覆盖 100%、机制覆盖 268/268 两次一致，但 A 长文契约误拒 `DB.Begin`（11/12）、B 一致性门禁命中通用模板句“共同构成”（11/12），自动稳定性仍未全部满足；plan-127 复跑 `book_score` 100.0/100.0、覆盖 100%、机制覆盖 279/279（多跳 127）两次一致且 `book_consistency` 0 矛盾，但两次 `longform_rounds` 均因机制档案坐标不在 `anchors` 白名单把 6/6 长文草稿判为 `citations absent from the evidence`（11/12，判定门禁 11/11），自动稳定性仍未全部满足；双盲人工复评部分待两名评审者对 plan-126/plan-127 新盲评包完成后补齐证据。

## plan-126 整改后确定性复核（2026-12-19 北京时间）

按 `core/book_benchmark.py --scaffold --source … --generate deterministic` 复跑 boltdb/C/Rust/Python retype：`book_score` 100.0、覆盖 100.0%、判定门禁 11/11（新增 `book_consistency` 0 矛盾）、`book_consistency` 对跨节数字/依赖/公开入口/章节归属/§ 引用/术语表/索引/模板与空项全过；机制覆盖读数 boltdb 268/268 解析（多跳 121）、Rust 33/177（多跳 7，断链 144 入 gaps）、retype 0/12（断链 12 入 gaps）。

## plan-126 整改后两次 LLM 复跑与盲评缺陷复核（2026-12-19 北京时间，待 blind re-score）

用当前工作树（plan-126 整改）按 plan-119 同一命令连续执行两次独立完整 `--generate llm` 受控构建（仅 `--slug`/`--out` 不同；源快照同 `boltdb__bolt` commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`；默认路由 `deepseek-main`/模型 `deepseek-v4-flash`，两次均 0 失败行、无 fallback/请求补丁/长文兜底；临时脚手架书运行后清理）：

- 命令：`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan126-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan126-llm-a|b.json`
- 报告/原始数据：`data/tmp/benchmarks/plan126-llm-{a,b}.json`、`plan126-llm-{a,b}-{longform.json,usage.jsonl,ledger.jsonl}`；汇总 `data/tmp/plan126-{a,b}-{summary,key,quality}.json`
- 手稿副本：`data/tmp/plan126-book-a/`、`data/tmp/plan126-book-b/`（各含 `manuscript/` 与 `book.toml`）
- 盲评包：`data/tmp/plan126-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`，仅正文章节 + `back/glossary.md` + `back/index.md`，不含报告/门禁/映射/评分）；映射只存于 `data/tmp/plan126-blind-mapping.json`

| 指标 | A（`plan126-llm-a`） | B（`plan126-llm-b`） | 判定 |
| --- | --- | --- | --- |
| 章节 | 6/6 | 6/6 | 一致 |
| 非空行（总行；叙述/代码） | 2,668（3,605；1,407/796） | 2,710（3,638；1,449/796） | 章均 444.7/451.7；Δ42 行 |
| 小节 / 图 / 表（表行） | 157 / 21 / 50（315） | 157 / 21 / 50（315） | 一致 |
| 源码坐标 / 符号 | 1,216 / 73 | 1,228 / 74 | 基本一致（Δ12 坐标、Δ1 符号） |
| 覆盖（包/单元/API） | 100.0%（2/26/90） | 100.0%（2/26/90） | 无缺口 |
| 调用机制（解析/总数 · 多跳 · 断链） | 268/268 · 121 · 0 | 268/268 · 121 · 0 | 与确定性 r12 一致 |
| `book_score` | 100.0/100 | 100.0/100 | 波动 0（≤5） |
| 基准门禁 | 11/12（判定门禁 11/11；`longform_rounds` 退出 1） | 11/12（判定门禁 10/11；`book_consistency` 1 条；长文 0 errors） | 两次各有 1 项失败且非同一门禁 |
| 生成 LLM 行 / token（入/出） | 79 / 96,120（62,302/33,818） | 82 / 54,624（23,211/31,413） | 场景 chapter-draft 58、review 15/18、summary 6 |
| 费用（CNY） | ¥1.402775 | ¥1.056927 | 默认路由提供全部行 |
| 总耗时（准备 + 门禁） | 163.355s（162.615 + 0.592） | 167.802s（167.086 + 0.575） | 均约 2.7 分钟 |
| 生成草稿接受（含 review 行） | 60/78（`section` 15/27；architecture 7/9、flows 6/9、tradeoffs 5/6；其余全接受） | 72/81（`section` 20/27；architecture 8/9、flows 8/9、tradeoffs 6/6；其余全接受） | 两次接受率不一致 |
| 自动长文 | 6 任务 / 21 调用 / 79 findings / 1 error / 5 accepted / 1 rejected | 6 任务 / 24 调用 / 60 findings / 0 errors / 6 accepted / 0 rejected | A 非全通过、B 全通过 |
| 长文 findings 分布 | architecture 32、flows 47 | architecture 28、flows 32 | 均 0 repairs/dropped |
| `failures` / `gaps` | `longform_rounds`（`identifiers absent from facts/excerpts: DB.Begin`）/ 含该失败与 79 findings | `book_consistency`（`boilerplate-prose:ch-1-bolt-db.md: generic template sentence: 共同构成`）/ 含该失败与 60 findings | 均 1 项门禁失败 |

两次用量全部由默认路由 `deepseek-main`（模型 `deepseek-v4-flash`，79/82 行）提供，0 失败行或估算失败行。`metrics.quality`：平均句长 39.9/39.8、超长行 1/2、重复句 11（1.3%）/13（1.4%）、术语最少/总 22/211 与 22/216、练习 24/24、章长 352–604（均 444.7）/354–608（均 451.7）、坐标最少 171/170、`book_quality` problems 0/0；`source_refs` A 1,150/1,150、B 1,162/1,162；`book_consistency` A 0 矛盾、B 1 条（通用模板句“共同构成”）。

与 plan-125 对照：章节 5→6、非空行 2,037/2,054→2,668/2,710、小节 129→157、图 18→21、表 39→50、坐标 678/700→1,216/1,228，覆盖与 `book_score` 均保持 100（新增机制覆盖 268/268、多跳 121、断链 0 与 r12 一致）；门禁由 10/11 与 11/11 变为两次 11/12（A 长文真实标识符 `DB.Begin` 被拒、B 一致性命中通用模板句“共同构成”，仍非同一门禁）；LLM 行 72/75→79/82、费用 ¥1.108679/¥0.982349→¥1.402775/¥1.056927、耗时 145.896/151.516s→163.355/167.802s；句长 39.2/39.8→39.9/39.8、重复句 1.3%/1.1%→1.3%/1.4%、术语最少 28/25→22/22（总 199/202→211/216）、章长均值 407.4/410.8→444.7/451.7。

盲评缺陷复核（A/B 同见）：旧错值 656/837/774/932/4,953/26 文件 0 处；规模统一 24 生产文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741）；正文 0 处 `testing`/`_test.go`/`main_test`；外部依赖 bolt 16 / cmd/bolt 17 与源码清单一致；`未记录生产调用路径/类型边` 0 处；公开入口 14+20+17+7+0+32=90 与覆盖 API 90 一致，术语表 bolt 58 + cmd/bolt 32 = 90；未导出单元 0 公开入口；职责域拆章 6 章（db/tx/bucket/cursor/node/cmd）；跨章链接用章名而非硬编码 §；6 章检查清单均 5 条/0 空项、常见误区各 2 条、`职责一句话` 0 处；索引重复 0、术语表 132 条；调用机制 268/268（多跳 121）覆盖路径表与部分长文。

仍存问题（待复评与后续修复）：① A 的 `longform_rounds` 因真实方法 `DB.Begin` 被判 `identifiers absent from facts/excerpts`（与 plan-125 的 `freelist.pending` 同类；B 生成阶段 architecture 草稿也误拒 `freelist.pending`），生成草稿拒收 A 18/78、B 9/81（`section` 15/27 与 20/27，另有“只有/最大”绝对断言误拒）；② B 的 `book_consistency` 命中 LLM 长文通用模板句“共同构成”而失败，两次失败门禁不同，自动稳定性未全部满足；③ 长文模板退化仍在：A 4/18、B 2/18 块呈通用模板（A：ch1 flows、ch3 architecture、ch5 flows、ch6 flows；B：ch2 architecture、ch6 flows），与二次盲评报告的 A4/B2 相同；④ 截断/空项仍存：抽表单元格无省略号截断（`50% bu`、`...function return`、`...sorted o`），正文引用截断（`tx.go:16` ...`on the。`、`cursor.go:9` ...`all。`、`node.go:358` ...`sizes.The first node will。`），ch2–5 的“依赖协作关系”空标题，`：—` 占位 8 处；⑤ 核心机制长文覆盖仍不完整：`meta.write` 0 处、`Cursor.search` 0 处（仅路径表含 8 处 `search`），ch5 的 node split/spill/rebalance 落在路径表/架构段而非完整流程长文；⑥ ch1 候选类型表声称“按规模列出”但顺序为 DB 570→meta 45→Stats 29→`batch`（50 行）→Options 26，非行数单调排序；⑦ 两名独立盲评复评尚未执行（待 blind re-score）。

## plan-127 整改后确定性复核（2026-12-19 北京时间）

plan-127 整改后按 `core/book_benchmark.py --scaffold --generate deterministic` 复跑 boltdb/C/Rust/Python retype（报告 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json`）：四语料 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11（`book_consistency` 0 矛盾），`longform_rounds` 无报告不计判定。boltdb 6 章/2,740 非空行/157 节/21 图/50 表/1,318 坐标/机制 279/279（多跳 127）/平均句长 40.9/重复句 16（2.4%）/长行 0；C 2 章/1,123 非空行/句长 36.7/重复 1.7%；Rust 7 章/3,469 非空行/句长 41.7/重复 1.3%；retype 6 章/2,818 非空行/句长 38.4/重复 1.4%。

缺陷回归证据：`ingest/mechanism_dossier.py` 为每个章节生成含多跳链、落点、不变量/失败与完整方法摘录的机制档案，ch3 覆盖 `inlineable`/`Bucket.maxInlineBucketSize`、ch1/ch2 覆盖 `freelist.pending_count`/`release`/`rollback`、ch5 覆盖 `node.split` 等；确定性产物无 `：—`/`50% bu`/空依赖标题/非单调单位表，跨章索引列全主责章；`_llm_contract` 接受 `DB.Begin`/`freelist.pending` 等限定名并拒绝未证实清理断言，`book_consistency` 不再把正常“共同构成”判模板。**此次未运行真实 LLM 构建**（成本约束下仅做确定性基准与单测），自动误拒率与模板退化的真实改善需下一次完整 LLM 复跑确认；两名独立盲评复评 ≥80 仍待执行，plan-119/125/126/127 均保持进行中。

## plan-127 整改后两次 LLM 复跑读数（2026-12-19 北京时间，待 blind re-score）

用当前工作树（plan-127 整改）按 plan-119 同一命令执行两次独立完整 `--generate llm` 受控构建（仅 `--slug`/`--out` 不同；源快照同 `boltdb__bolt` commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`；默认路由 `deepseek-main`/模型 `deepseek-v4-flash`，0 失败行、无 fallback/请求补丁；两次并发执行、各自独立脚手架，运行后已清理）：

- 命令：`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan127-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan127-llm-a|b.json`
- 报告/原始数据：`data/tmp/benchmarks/plan127-llm-{a,b}.json`、`plan127-llm-{a,b}-{longform.json,usage.jsonl,ledger.jsonl}`；汇总 `data/tmp/plan127-{a,b}-{summary,key,quality}.json`
- 手稿副本：`data/tmp/plan127-book-a/`、`data/tmp/plan127-book-b/`（各含 `manuscript/` 与 `book.toml`）
- 盲评包：`data/tmp/plan127-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`，仅正文章节 + `back/glossary.md` + `back/index.md`，不含报告/门禁/映射/评分）；映射只存于 `data/tmp/plan127-blind-mapping.json`

| 指标 | A（`plan127-llm-a`） | B（`plan127-llm-b`） | 判定 |
| --- | --- | --- | --- |
| 章节 | 6/6 | 6/6 | 一致 |
| 非空行（总行；叙述/代码） | 2,921（3,865；1,661/796） | 2,926（3,875；1,666/796） | 章均 486.8/487.7；Δ5 行 |
| 小节 / 图 / 表（表行） | 157 / 21 / 50（314） | 157 / 21 / 50（314） | 一致 |
| 源码坐标 / 符号 | 1,421 / 75 | 1,409 / 75 | 基本一致（Δ12 坐标、符号一致） |
| 覆盖（包/单元/API） | 100.0%（2/26/90） | 100.0%（2/26/90） | 无缺口 |
| 调用机制（解析/总数 · 多跳 · 断链） | 279/279 · 127 · 0 | 279/279 · 127 · 0 | 与确定性 r13 一致 |
| `book_score` | 100.0/100 | 100.0/100 | 波动 0（≤5） |
| 基准门禁 | 11/12（判定门禁 11/11；`longform_rounds` 退出 1，6 errors） | 11/12（判定门禁 11/11；`longform_rounds` 退出 1，6 errors） | 判定门禁全过，两次同一长文门禁失败 |
| 生成 LLM 行 / token（入/出） | 63 / 90,767（49,400/41,367） | 63 / 115,434（75,122/40,312） | 场景 chapter-draft 57、summary 6（长文 6 草稿失败后无 review） |
| 费用（CNY） | ¥1.525563 | ¥1.678227 | 默认路由提供全部行 |
| 总耗时（准备 + 门禁） | 194.466s（193.687 + 0.630） | 191.791s（191.023 + 0.612） | 均约 3.2 分钟 |
| 章节生成草稿接受 | 54/56（`section` 25/26、architecture 6/6、flows 6/6、tradeoffs 5/6；lead/summary 全接受） | 54/56（`section` 26/26、architecture 6/6、flows 6/6、tradeoffs 4/6；lead/summary 全接受） | 仅各拒 2 项；账本合计 62 行接受 54/拒 8（含长文 6 拒收） |
| 自动长文 | 6 任务 / 6 调用 / 0 findings / 6 errors / 0 accepted / 6 rejected | 6 任务 / 6 调用 / 0 findings / 6 errors / 0 accepted / 6 rejected | 全部因机制坐标不在 `anchors` 白名单被拒，评审未运行 |
| `failures` / `gaps` | `longform_rounds`（`citations absent from the evidence`）/ 含该失败与 0 findings | `longform_rounds`（`citations absent from the evidence`）/ 含该失败与 0 findings | 均 1 项门禁失败 |

两次用量全部由默认路由 `deepseek-main`（模型 `deepseek-v4-flash`，63/63 行）提供，0 失败行或估算失败行。`metrics.quality`：平均句长 38.9/38.5、超长行 3/4、重复句 16（1.2%）/13（0.9%）、术语最少/总 23/220 与 23/222、练习 24/24、章长 392–661（均 486.8）/393–658（均 487.7）、坐标最少 186/187、`book_quality` problems 0/0；`source_refs` A 1,355/1,355、B 1,343/1,343；`book_consistency` A/B 均 0 矛盾。

与 plan-126 对照：非空行 2,668/2,710→2,921/2,926、坐标 1,216/1,228→1,421/1,409、机制 268/121→279/127，结构保持 6 章/157 节/21 图/50 表；`book_consistency` 由 A 0/B 1 变为两次 0；章节生成契约拒收由 18/9 降至各 2（A `sort.Interface`、`CLI`；B `之首`+`MVCC`、未证实清理+`meta.pageSize`）；但长文由 plan-126 的 A 5 accepted/1 error、B 6 accepted/0 error 退化为两次 0 accepted/6 errors：`ingest/longform_evidence.py` 将 `mechanisms` 纳入证据并把机制档案坐标送入提示词，而任务 `anchors` 白名单只取 `evidence["anchors"]`（units/paths/invariants/failures），`longform_apply._citation_problems` 把 LLM 引用的真实机制坐标（如 `db.go:698`、`freelist.go:111`、`tx.go:457`）全部判为不在证据，长文三节回退确定性文本、评审（findings）未运行。

盲评缺陷复核（A/B 同见）：旧错值 656/837/774/932/4,953/26 文件 0 处；规模统一 24 生产文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741）；正文 0 处 `testing`/`_test.go`/`main_test`；`职责一句话` 0 处、`：—` 0 处（plan-126 为 8）、`50% bu`/`sizes.The` 0 处、词中截断与空标题 0 处（`sorted o` 仅命中合法 “sorted order”）、未证实清理断言 0 处、`未记录生产调用路径/类型边` 0 处；术语表 132 条、索引 77 主/94 子/42 参见且重复 0；机制词频显著上升（split 19/16、spill 10/8、rebalance 24/22、Commit 51/54、`meta.write` 1/1、freelist 251/235、search 33/32、pending 37/25、rollback 6/6、inlineable 5/3、mmap 25/24）。

仍存问题（待修复与复评）：① 机制坐标未纳入长文 `anchors` 白名单导致两次全部 6 个长文草稿被拒（`longform_rounds` 失败、0 评审/0 findings），长文 LLM 内容实际未进入手稿（回退确定性机制块）；② ch2–5「依赖协作关系」列 “共 12 条，按引用次数列出：” 却无条目（跨章去重删掉与 ch1 重复的依赖行，A/B 各 4 处）；③ 生成契约仍误拒少量真实符号/断言（A `sort.Interface`、`CLI`；B `之首`/`MVCC`/未证实清理/`meta.pageSize`）；④ A/B token 与费用差异（90,767 vs 115,434；¥1.525563 vs ¥1.678227）主要来自 prompt token（49,400 vs 75,122）而调用数一致；⑤ 两名独立盲评复评尚未执行（待 blind re-score）。

## 事实位

`docs/plan/quality-validation/`；报告与盲评包见 `data/tmp/benchmarks/plan119-llm-{a,b}.json`、`data/tmp/plan119-blind/`、`data/tmp/benchmarks/plan125-llm-{a,b}.json`、`data/tmp/plan125-book-{a,b}/`、`data/tmp/plan125-blind/`、`data/tmp/benchmarks/plan126-llm-{a,b}.json`、`data/tmp/plan126-book-{a,b}/`、`data/tmp/plan126-blind/`、`data/tmp/benchmarks/plan127-llm-{a,b}.json`、`data/tmp/plan127-book-{a,b}/`、`data/tmp/plan127-blind/`、`data/tmp/plan127-blind-mapping.json`、`data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json`。

## plan-128 方法重置取代说明

plan-119～plan-127 的「盲评→逐条补丁→复跑」循环由 plan-128 取代：新生成目标为参照标定的机制优先成书（`docs/plan/reference-method/plan.md`），验证分两层——快层无 LLM 断言（机制叙事/坐标/样板/比例/一致性）与评审节点层独立双盲评分（`benchmark-rubric.md` 门槛不变）。本节已有的 plan-119～plan-127 读数保留为历史对照；后续复跑与盲评不再针对旧式表格式骨架，按 plan-128 评审节点执行，并同步记录机制叙事是否进入 LLM 长文、`longform_rounds` 与成本/耗时。
