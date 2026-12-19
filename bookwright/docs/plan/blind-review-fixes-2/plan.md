# 二次盲评暴露缺陷整改（plan-126）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**计划 126**——整改 plan-125 二次双盲复评暴露的数据口径、正文模板、流程覆盖与图表问题。
>
> **状态：进行中**（工具链整改已落地并有回归测试与确定性基准读数；两次完整 LLM 复跑已完成并备好匿名盲评包；仍开：两名独立盲评复评 ≥80（待 blind re-score），未标完成。）

## 现状

plan-125 后二次盲评 A/B 仍为 63/70 与 51/56（折算 66.3/73.7、53.7/58.9，均低于 80）：外部依赖统计矛盾（8 vs 15/17）、路径表与“未记录生产调用路径/类型边”冲突、单包按体量拆章、核心算法/流程缺长文、图例/表文截断、排序/排名不符、未导出方法计公开入口、跨章引用硬编码、检查清单/误区空项、index 重复/glossary 计数矛盾、longform 模板退化/截断与部分事实错误。

## 动作

统一内外部依赖统计与截断说明；修复路径表与文案互斥并补多跳流程；按职责域拆章；补核心机制长文与完整 evidence；清理图表截断/排序/公开入口口径/跨章引用/空项；index 去重与 glossary 计数一致；增加 longform 模板退化、截断与事实错误检测重写。

## 验收

两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖/样板 ≥3，问题有测试与证据。

## 事实位

`docs/plan/blind-review-fixes-2/`。

## 整改结果（2026-12-19 北京时间）

- **统计单一来源**：`Module.as_dict` 保留全部 `depends_on`（外部依赖不再截断为 8），新增 `source_model.dependency_split` / `package_public_entries` / `inventory_stats`；`public_api_count` 对明确非公开单元返回 0；各生成器与术语表/镜像统计改用同一口径。`audit/book_consistency.py` 新增跨节一致性门禁（总览/包表/依赖数/公开入口/章节归属与跨章索引/§ 引用/术语表计数/索引重复/路径文案互斥/模板句与空项），已接入 `make.py` 与 `book_benchmark`。
- **职责域章节规划**：`chapter_plan` 以调用路径/共享文件/机制词与互引文件合并社区（`chapter_groups._mechanism_communities`），章节标题与 blurb 使用机制/文件标签；`outline._chapter_owners`/`_annotate_overview` 记录全部主责章节，跨章索引列出同包全部章节。
- **多跳流程覆盖**：Go 适配器在包级共享结构体字段索引，记录同类型调用与声明表（含私有/静态辅助函数）；`_base.resolve_paths` 解析跨文件/私有/同类型多跳链并只保留已解析链；`source_coverage` 与 `book_benchmark` 新增 `mechanism` 指标（paths/resolved/broken/multi_hop/entries/ratio），断链作为 gaps 暴露。
- **模板/事实完整性**：长文 fallback 去除空泛模板句并改用完整句截断（`lib/_clip.py`）；`lib/_llm_contract.py` 增加模板句、绝对/排名断言、半句/空项/省略号、精确 `Type.member` 标识符检查，提示词同步加入约束；图表改为换行不截断、移除占位行，图/表/索引/术语表/检查清单编号与计数对齐；题目与默认语言包、模板版本同步（`template-version` 6）。

**确定性回归（r12，`data/tmp/benchmarks/plan126-r12-*.json`）**：boltdb 6 章 / 3,566 行（非空 2,590）、C 2 章 / 1,284 行、Rust 7 章 / 4,458 行、Python retype 6 章 / 3,723 行；四者 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11、`book_consistency` 0 矛盾；调用机制读数 boltdb 268/268（多跳 121）、Rust 33/177（多跳 7，144 条断链入 gaps）、retype 0/12（12 条断链入 gaps）。真实 LLM 复跑已完成（见下节），二次盲评复评仍待执行，列为剩余验收。

## LLM 验证复跑结果（2026-12-19 北京时间，待 blind re-score）

按 plan-119 同一命令对 boltdb 源快照（commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`）连续执行两次独立完整 `--generate llm` 受控构建（仅 `--slug`/`--out` 不同；默认路由 `deepseek-main`/模型 `deepseek-v4-flash`，0 失败行、无 fallback/请求补丁/长文兜底；临时脚手架书运行后已清理）：

- 命令：`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan126-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan126-llm-a|b.json`
- 报告与原始数据：`data/tmp/benchmarks/plan126-llm-{a,b}.json`、`plan126-llm-{a,b}-{longform.json,usage.jsonl,ledger.jsonl}`；汇总 `data/tmp/plan126-{a,b}-{summary,key,quality}.json`
- 手稿副本：`data/tmp/plan126-book-a/`、`data/tmp/plan126-book-b/`（各含 `manuscript/` 与 `book.toml`）
- 盲评包：`data/tmp/plan126-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`，仅正文章节 + `back/glossary.md`/`back/index.md`，不含报告/门禁/映射/评分）；映射只在包外 `data/tmp/plan126-blind-mapping.json`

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

- 质量与可读性（`metrics.quality`，A/B）：平均句长 39.9/39.8，超长行 1/2，重复句 11（1.3%）/13（1.4%），术语最少/总 22/211 与 22/216，练习 24/24，章长 352–604（均 444.7）/354–608（均 451.7），坐标最少 171/170，`book_quality` problems 0/0。
- 一致性与引用：`book_consistency` A 0 矛盾、B 1 条（通用模板句“共同构成”）；`source_refs` A 1,150/1,150、B 1,162/1,162；`book_score` 污染项 15/15、空壳门禁 0/0、跨章引用 12/12。
- 盲评缺陷复核（A/B 同见）：旧错值 656/837/774/932/4,953/26 文件 0 处；规模统一 24 生产文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741）；正文 0 处 `testing`/`_test.go`/`main_test`；外部依赖 bolt 16 / cmd/bolt 17 与源码清单一致；`未记录生产调用路径/类型边` 0 处；公开入口 14+20+17+7+0+32=90 = 覆盖 API 90，术语表 bolt 58 + cmd/bolt 32 = 90；未导出单元 0 公开入口；职责域拆章 6 章（db/tx/bucket/cursor/node/cmd）；跨章链接用章名而非硬编码 §；6 章检查清单均 5 条/0 空项、常见误区各 2 条、`职责一句话` 0 处；索引重复 0、术语表 132 条；调用机制 268/268（多跳 121）覆盖路径表与部分长文。
- 仍存问题：① A 的 `longform_rounds` 把真实方法 `DB.Begin` 判为 `identifiers absent from facts/excerpts`（plan-125 同类真实标识符误拒未关闭；B 生成阶段 architecture 草稿也误拒 `freelist.pending`），生成草稿拒收 A 18/78、B 9/81（`section` 15/27 与 20/27，另有“只有/最大”绝对断言误拒）；② B 的 `book_consistency` 命中 LLM 长文通用模板句“共同构成”导致门禁失败，两次失败门禁不同，自动稳定性未全部满足；③ 长文模板退化仍在：A 4/18、B 2/18 块呈通用模板（A：ch1 flows、ch3 architecture、ch5 flows、ch6 flows；B：ch2 architecture、ch6 flows），与二次盲评报告的 A4/B2 相同；④ 截断/空项仍存：抽表单元格无省略号截断（`50% bu`、`...function return`、`...sorted o`），正文引用截断（`tx.go:16` ...`on the。`、`cursor.go:9` ...`all。`、`node.go:358` ...`sizes.The first node will。`），ch2–5 的“依赖协作关系”空标题，`：—` 占位 8 处；⑤ 核心机制长文覆盖仍不完整：`meta.write` 0 处、`Cursor.search` 0 处（仅路径表含 8 处 `search`），ch5 的 node split/spill/rebalance 落在路径表/架构段而非完整流程长文；⑥ ch1 候选类型表声称“按规模列出”但顺序为 DB 570→meta 45→Stats 29→`batch`（50 行）→Options 26，非行数单调排序；⑦ 两名独立盲评复评尚未执行（待 blind re-score），本计划保持进行中，不标完成。
