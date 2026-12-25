# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **单章复评闭环整改（`plan-148`/`plan-152`，rf-472/473/474/476）**：单章评审包与受控重建跑通后，评审暴露的生成缺陷逐项在工具链层收口：架构段与取舍段改为确定性产出（模型只写总览与流程），后置长文评审任务集收窄为 flows；`trim_citation_wall` 只删纯坐标括号组并支持 en dash 区间，`dedupe_step_sentences` 在定稿草稿上按坐标集去重；机制事实表分块行数放宽、路径表表前披露总数/去重数/列出条数；读者视图按出现位置剥离 longform 标记，句子截断按句界（拉丁句末只在词尾切句，取反 `!` 与 `!=` 不再被当句末）；`repair_call_brackets` 为缺右括号的句末补齐；评审回稿不可读时按同上下文有界重问并记账 `repair_of`；误区句不变量类型按实际种类标注；取舍段注入注释级依据与不变量原文；模板句、残句与延伸题去重；`design_lifecycle` 抽取受管标记、锁契约与脏页缓存读路径；单节坐标密度上限默认 50→90。最新复评读数与剩余缺陷见 `plan-148`/`plan-152` 现状与 `rf-476`。

- **plan-135 生成缺陷门禁与质量缺陷回归（plan-142/135）**：新增 `audit/quality_defects.py` 与五项缺陷检查（分层图缺边/空壳、类型表计数、小节编号、术语占位、跨节模板），并入 `book_claims` 跨节模板统计；`figurequality` 计入/豁免分层图入向边；`_llm_contract` 有界修复与 `_runscope` 拒收口径统一；模板版本升至 10，`max_excerpt_lines` 配置登记，章节事实/坐标/字段模型与图示/template 回归覆盖。

- **plan-144 受控单章运行与批次预算治理**：`lib/_runscope.py` 统一章作用域、预算与追加式账目，`lib/_llm.py` 在每次调用前检查预算/失败账目与章作用域（域外或超限拒绝且不触发 provider，单次失败不自动重试并记录原因）；`audit/paid_gate.py`/`core/book_benchmark.py` 增加通用 `--chapter` 作用域、`--budget`/`--ledger`，报告记录作用域与受影响文件；新增 `core/controlled_run.py` 批次（离线闸门→受控单章运行→12/12 检查→自包含评审包→`data/tmp/controlled-runs/` 报告/账目，`run-long` 后台一次收结论），预算配置登记在 `llm_settings.json [budget]`；新增拒绝路径零调用、单次失败不重试、作用域与批次可重复性单测；未产生付费调用。

- **plan-142 机制段模型重写与单章生成架构**：按章节单元 selector 隔离 units/paths/mechanisms/core targets/template context，跨单元被调改为有向证据注入；机制 prompt 注入完整赋值右值、条件/分支、失败与恢复、持久化/校验/清理顺序、声明坐标与单一计数；机制总览/流程/取舍叙述由 LLM 重写，确定性深读改为事实/坐标证据表；`_prose_rules`/`_llm_contract` 新增截断引文、跨章符号、计数冲突、必需事实覆盖与跨章/术语表占位校验，拒绝计数回退并可离线回放；`analyze`/`book_benchmark` 增加通用 `--chapter` 单章路径（共享 state/inventory/outline 不变）。新增/更新 selector 隔离、事实注入覆盖、契约/回放、单章路径单测；未消耗付费额度。

- **plan-143 单章试点验证协议与评审包自包含**：`audit/review_packet.py --chapter` 增加自包含只读单章评审包（目标章、书末术语表、被明确引用章节快照、书级地图/目录、坐标源码快照与输入 sha256 清单），白名单输入不读基准报告/自动分/他评；`benchmark-rubric.md` 定义单章诊断与整书终验两级验收、双评审流程、折算与记录模板；只读复核区分测量偏差与真实缺陷并记录 64.2/100 可比基线；新增单测与文档门禁通过，未消耗付费额度。

- **plan-135 WP-6 离线收口清零（`file_length` 0 违例与 `test_audit_check_architecture` 86/86）**：修复 `test_the_real_toolchain_satisfies_every_rule` 在 `BOOK_TEST_GUARD` 下的日志目录冲突（改用临时书根），并将 `audit/arch_wiring.py` 的 `referenced_modules` 改为直接扫描 `PY_ROOT` 而非可变的 `_config.TOOLCHAIN_ROOT`（`test_audit_check_architecture` 86/86 OK）；拆分 2 个超限测试文件：`src/test/test_ingest_chapters_sections.py`（`1,369 → 749` 行，拆出 `test_ingest_chapters_figures_surface.py` `637` 行，59+24=83 项全绿）与 `src/test/test_languages.py`（`1,492 → 800` 行，拆出 `test_languages_branches.py` `715` 行，73+48=121 项全绿）；按行为等价方式拆分/收紧 14 个文件中的 20 处超长函数（`audit/file_length.py` **0** 超限文件、**0** 超长函数棘轮告警），并清理 `lib/_mechanism_depth.py` 拆分时短暂产生的重复函数定义。`check_architecture.py`、`plan_coverage.py` 与相关 11 个单测套全部通过（`test_ingest_mechanism_integrity` 余 2 处既有 `_config` 临时目录泄漏与 1 处 `可证主干` 旧断言）；在线两次 `--generate llm` 复跑与双盲评（≥80）仍需本地模型凭证与评审执行。

- **plan-135 WP-6 剩余 5 个超限源码文件拆分与文档数字同步**：按行为等价方式拆出 5 个辅助模块，所有源码文件均降至 `file_length` 上限（1,000 行）以下——`audit/check_architecture.py`（`1,125 → 921` 行，拆出 `audit/arch_wiring.py`，经包装器保留 `MAKE_PY` 补丁兼容）、`ingest/chapter_body.py`（`1,058 → 948` 行，拆出 `ingest/chapter_body_tail.py`）、`ingest/languages/java.py`（`1,056 → 769` 行，拆出 `ingest/languages/_java_lex.py` 并消除重复正则定义）、`ingest/outline.py`（`1,083 → 733` 行，拆出 `ingest/outline_targets.py`）、`lib/write_checks.py`（`1,023 → 844` 行，拆出 `lib/_mechanism_depth.py`）。同步修正 `plan.md`（`plan-128` 仍写旧读数 `0.397 → 0.526`、`plan-135` 源码超限已清零）、`docs/plan/reference-method/plan.md`（模板包版本 `8 → 9`）与 `review-findings.md`（`chapter_body.py` `1000 → 948` 行）。剩余 `file_length` 超限仅 2 个测试文件与长函数棘轮基线，待后续分批处理。

- **plan-135 WP-6 摘录上限封顶与文件长度首批拆分（通用工具链）**：从 `ingest/design_sections.py` 拆出 `ingest/design_excerpts.py`（`1,020 → 941` 行），并默认以 `DEFAULT_MAX_EXCERPT_LINES = 16`（可通过 `generation.max_excerpt_lines` 覆写）截断超长完整方法体为合法起始区间，避免入口/CLI 章被长代码围栏压低叙事比；从 `core/actions.py` 拆出 `core/actions_dispatch.py`（`1,005 → 986` 行，无下划线前缀符合架构规范）。跨仓验证：BoltDB（Go）6 章全部 `narrative_ratio ≥ 0.45`（`ch-1` `0.424 → 0.477`、`ch-2` `0.545`、`ch-3` `0.541`、`ch-4` `0.609`、`ch-5` `0.567`、`ch-6` `0.409 → 0.469`，整体 `0.495 → 0.526`），`paid_gate --round 1` 保持 `allowed: true` / **99.9/100**（`readability` `4.94`、`avg_sentence_chars` `28.5`、`read_violations` `0`）；SDS（C，`antirez/sds`）整体 `narrative_ratio` `0.456 → 0.463`（`ch-1` `0.412 → 0.421`、`ch-2` `0.599`、`ready: true`），`readability` `4.67`（`avg_sentence_chars` `30.8`）。`check_architecture.py`、`plan_coverage.py`、83/83 + 5/5 单测通过；`file_length` 剩余 5 源码文件与 2 测试文件待后续分批拆分。

- **模板包版本升至 9 与 H2 存量书同步（plan-128）**：`src/python/lib/_defaults/template-version.json` 从 `8` 升至 `9`，与此前已新增的 `proxy.*`、`quality.{min_mechanism_depth_pct,max_template_line_ratio,max_cross_chapter_template_lines,max_reader_markers}` 及 `baselines/source_coverage.json` 种子对齐；更新 `test_core_scaffold_branches.py` 与 `test_core_template_sync.py` 断言；库内已跟踪书 `books/h2-source-code-analysis` 经 `template_sync.py` 迁至模板版本 9（`--check` 为 `up_to_date: true`，`book_proxy` 不再因缺 `[proxy]` 报错）；新脚手架 BoltDB（`BoltDB 源代码解析`，Go）确定性基准复核 `book_score` 100.0/100、覆盖 100.0%、11/11 门禁通过。付费 `--generate llm` 复跑与双盲评仍待在有模型凭证环境下执行。

- **plan-135 离线 QA 阻塞修复与 BoltDB 新书确定性验证**：`ingest/api_sections.py` 为 `_index_listing` 文本索引围栏补齐确定性 `<!-- 围栏 ... -->` id；`lib/book_claims.py` 对单元索引行（`name（pkg，kind） — coord`）改为校验真实单元名而非英文类别词；`lib/_prose_format.py` 在 `normalize_markdown` 中跳过练习题加粗题干行，避免换行折断与误断句；`audit/content_depth.py` 让术语表限定名（如 `Tx.Commit`）覆盖成员短名（如 `Commit`）。以新书 `BoltDB 源代码解析`（Go，`https://github.com/boltdb/bolt.git`）验证通过：`book_score` 100.0/100、覆盖 100.0%、基准门禁 11/11、`book_consistency` 0 违例、`book_proxy` 通过、`fence_ids` 与 `content_depth` 通过、`audit_exercises` 6/6 章合格（每章 4 题，共 24 题；默认全书下限 50 为大书口径），相关 120 项单测全绿。付费 LLM 复跑与双盲评仍待执行。

- **H2 存量书模板迁移（plan-128 前置）**：`template_sync` 将 `books/h2-source-code-analysis` 从模板版本 0 迁至 8，补 `baselines/{narrative,shape}.json` 与 `meta/config/{base,style}.json`（复制树级已调优配置以保持既有门槛，再补缺失 `diagrams.markers`），`--check` 通过；迁移前后基准 `book_score` 45.0、`book_quality` problems 1 不变，基准门禁 10/12→11/11，H2 内容门禁恢复通过；同步刷新 H2 `function-length` 基线并修正 `commit_domain` 域推导与覆盖率测试阈值隔离；未重生成手稿/产物。

- **多语言基线门禁收敛（plan-118/plan-131）**：5 语料并发确定性基线跑通；修复标题/跨章引用空格、图示门禁嵌套围栏、Go 测试依赖计数与误区续行误判后，Go/Python/Rust 基线相关门禁恢复通过；`p0`/`docs` 门禁保持全绿。

- **跨章引用标题空格一致性与并发评估基线（plan-118/plan-131）**：`lead_sections.space_text` 对标题同样做中文/拉丁间距规整，`chapter_body._cross_target` 与跨章索引使用规整后的标题，Go/Python/Rust 基线书的 `crossrefs` 门禁恢复通过；5 路并发确定性基线已落到 `data/tmp/benchmarks/plan131-base-*.json`。

- **基准报告增机制链读数（plan-118/plan-131）**：`book_quality` 从 `state/outline.json` 按章统计 resolved paths、中间步骤数与不同落点数（`mechanism_paths`/`mechanism_steps`/`mechanism_sinks`），进入逐章与总计并写入 `book_benchmark` 基准报告；测试覆盖新字段。

- **长句分段收紧与旧模板引用迁移（plan-128）**：`lib/_prose_format.py` 句子上限 48→36、长句分句切点补入顿号 `、`（仅超限句按保护段外切分），`chapter_sections.py` 误区句带章号；`core/template_sync.py` 对模板版本 <7 的 `deep_dive` 旧固定引用 `§{num}.3` 迁移为角色引用 `{api_ref}`。H2 脚手架确定性基准平均句长 48.0→43.4（≤45）、33 章/818.9 非空行/二级节 12.03、三级节 25.76、围栏 13.09、`book_score` 100、门禁 11/11；boltdb 平均句长 35.6、重复句比 1.0%、其余形态不变、`book_score` 100、门禁 11/11。

- **重复句去重按句级保护与模板参数化（plan-128）**：`lib/_prose_dedupe.py` 不再因整行含引用/坐标就跳过整行去重，改为逐句保护（受保护句保留且不进共享 key）；本章术语参考行改用 `glossary_ref_chapter` 模板并带章号（`第{num}章`）；包级依赖复用句带本章号。boltdb 确定性基准重复句比 2.1%→0.9%（目标 ≤1%）、平均句长 38.2，二级节 12.17/章、三级节 25.0/章、围栏 10.33/章、表行 52.33，`book_score` 100、门禁 11/11。

- **章末支撑尾节归组导航（plan-128）**：`ingest/chapter_body.py` 把本章小结、延伸思考、阅读检查清单、跨章索引、延展阅读收进一个顶层二级标题「回顾与导航」（标签取自 `templates.toml` 的 `support_group`，书可整份改写），各节降为 `### {章}.{组号}.{序} ` 子标题；`style_schema.py` 登记新模板键。boltdb 确定性基准形态达标：二级节 16.17→12.17/章（区间 6–14）、三级节 20.0→25.0/章（≥10）、代码围栏 10.33/章（≥10）、表行 52.33/章（≤130）、平均句长 39.1（35–45）、`book_score` 100、门禁 11/11；重复句比 2.1%（目标 ≤1%）与 H2 长句（48.0）仍待收口。

- **机制叙事子标题与源码摘录模板化（plan-128）**：`ingest/design_sections.py` 的三条机制叙事小节改为编号 `###` 子标题（证据综述/核心证据/约束/摘录），并按 `generation.max_section_excerpts`（默认 3）附带完整源码摘录，子标题与摘录导语取自 `templates.toml` 新增的 `narrative_*` 模板键；`style.json`、`config-schema.json` 与配置手册同步登记该键；`baselines/manifest.json` 新增 `shape.json` 记录种子并在 `manuscript/baselines.py` 登记归属。boltdb 确定性基准形态：三级节 8.0→20.0/章、代码围栏 5.17→10.33/章、二级节仍 16.17/章（待压到 ≤14），`book_score` 100、门禁 11/11 不变。

- **章节小节标题层级修正（plan-128）**：`ingest/api_sections.py` 与 `ingest/risk_sections.py` 的二级编号子节（公开单元分类/逐类导读/源码坐标明细/实质单元索引/失败路径/调用路径/不变量）改用 `###`/`####`，不再与二级节同级；boltdb 确定性基准形态由二级节 24.17/章、三级节 2.0/章改善为 16.17/章、8.0/章（`book_score` 100、门禁 11/11 不变）；相关章节/刷新/一致性测试断言同步。

- **基准报告新增形态读数（plan-128）**：`core/book_benchmark.py` 的 `metrics.counts` 增加 `level2`/`level3`/`fences`，并新增 `metrics.shape`——每章均值的非空行、二级节、三级节、代码围栏与表行，用于对照 plan-128 的生成形态区间（`test_core_book_benchmark.py` 同步断言）。

- **参照读数与生成形态区间落档（plan-128）**：对参照书跑基准与形态剖面（`data/tmp/benchmarks/plan128-h2-reference.json`、`plan128-shape-profile.json`）：13 章/36,640 非空行/564 节/595 图/185 表、门禁 11/11、平均句长 39.6、重复句比 0.4%、三级节 34.0/章、代码围栏 89.09/章；当前确定性生成 boltdb 6 章/460.8 非空行、二级节 24.17/章、三级节 2.0/章、围栏 5.17/章。生成形态区间定为：二级节 6–14/章、三级节 ≥10/章、围栏 ≥10/章、表行 ≤130/章、平均句长 35–45、重复句比 ≤1%、无 <150 非空行薄章；`narrative_ratio` 与 `mechanism_sections` 在参照书上失真（0.164、0），不采纳为参照区间。

- **机制优先生成零成本可读性打磨（plan-127/128 复核，rf-407/rf-408）**：`lib/_prose_format.py` 暴露 `split_sentence_list`，`lib/_prose_dedupe.py` 按归一化长句拆分后的句界取去重 key，模板尾句不再跨章重复；`「…」` 源码引文在 `lib/_sentences.py`、`_prose_format.py`、`_prose_dedupe.py` 与 `audit/book_consistency.py` 中作为整体保护，修复英文句点引文中断与源码注释 `§9` 被误判为章节引用（retype 确定性门禁 10/11→11/11）。`ingest/mechanism_dossier.py` 新增 `chains_of`/`chain_text`/`sink_groups`/`summarize_sinks`，`reference_brief.py`/`design_fallbacks.py`/`design_sections.py` 把机制叙事按角色分工：总览给主链与按 owner 汇总的落点、架构给机制拓扑、流程展开多入口 `chains` 与端点坐标、权衡给约束与代价，长链按步分号分段控制超长句。`source_model.unit_responsibility` 用声明种类/行数/公开入口/调用关联替代「源码未提供职责摘要」等占位；打包默认与树级 `templates.toml`、`architecture.py`、`chapter_body.py`、`lead_sections.py`、`chapter_sections.py` 为图注、学习目标、检查清单补图号或章号。回归：`test_lib_prose_dedupe.py`、`test_audit_book_consistency.py`、`test_ingest_reference_method.py`、`test_core_book_benchmark.py` 增补尾句去重、引文保护、机制多链、无占位、质量读数与确定性基准指标断言。五语料确定性前后报告 `data/tmp/benchmarks/plan129-{before,after}-{boltdb,c,rust,retype,h2}.json` 均 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11（retype 10/11→11/11）：重复句比 boltdb 2.9→2.1%、C 2.0→1.4%、Rust 1.5→1.0%、retype 1.5→0.8%、H2 1.9→2.0%；平均句长 boltdb 43.8→39.1、C 37.8→35.1、Rust 43.3→40.8、retype 39.1→38.2、H2 56.1→48.0（仍高于 45、只报问题，长行 2→0），机制小节数不变（30/10/35/30/165）、叙述比基本持平。此次验证只跑确定性基准与单测，未跑 `--generate llm` 复跑；LLM 两次复跑、长文锚点回归与盲评复评仍待评审节点。

- **参照标定的机制优先成书方法重置（plan-128）**：新增通用 `ingest/reference_brief.py`，从调用图/单元/路径/事实派生机制与领域优先级、数据结构、关键流程、经典设计、风险与 `expected_sections`/`diagram_types`（不读参照书、不写书名/仓库名）；`chapter_body` 按参照骨架重排章节：每章以 `机制总览` 叙事开篇，随后 `经典设计与风险要点`、`关键流程与协作机制`、`经典设计与权衡`、`深读要点`，包表、类型表、API 坐标、失败/调用/不变量表、依赖表与图示降为支撑附录并保持编号连续；`design_fallbacks` 流程叙事改为机制档案先行；`chapter_plan` 规划证据附带 `reference_brief`；术语表/索引/练习/小结的 `§` 引用统一按新骨架计算。语言包与打包默认同步改写机制优先提示词（`lead`/`summary`/`section`/`architecture`/`flows`/`tradeoffs`/`plan`），模板同步改写并新增 `mechanism_overview_intro`、`deep_dive` 改用 `{api_ref}`，打包模板版本 6→7；`style.json` 新增 `generation.max_mechanism_overviews`、`quality.narrative_ratio_min`、`quality.mechanism_sections_min` 并登记 `config-schema`/`style_schema`/配置手册。`audit/book_quality.py` 新增 `narrative_metrics`（叙述/结构/表格/图块行与叙述比）、机制小节计数与 `reviewer_readiness` 复合读数，基准报告 `metrics.quality.readings.narrative` 与 `reviewer_readiness` 同步输出，默认阈值 0 只报数；新增 `test_ingest_reference_method.py` 断言机制总览含真实符号/坐标、叙事先于附录、叙述/表格比例、无占位/截断、确定性零 LLM 调用。四语料确定性前后基准（`data/tmp/benchmarks/plan128-{before,after}-{boltdb,c,rust,h2}.json`）均 `book_score` 100、判定门禁 11/11：boltdb 2,828 行/叙述比 0.557/就绪 100，C 1,134/0.518/100，Rust 3,567/0.595/100，H2 脚手架 24,432/0.710/94（均值句长问题只报数）；方法文档 `docs/plan/reference-method/`、plan-127/quality-validation 取代说明、台账与文件夹地图同步；后续 LLM 两次复跑与盲评复评仍待执行。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
- [`archived_changelog.0.8.md`](../archive/v0.8/archived_changelog.0.8.md) — 0.8
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10
