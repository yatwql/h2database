> 涵盖版本：0.10
> 归档时间：2026-12-21
## [0.10-dev]（已归档）


- **H2 公开类型源码范围索引补齐覆盖缺口（`rf-434`）**：新增通用 `ingest/type_index.py` 维护每章紧凑的公开类型源码范围索引（按 `[chapters.packages]` 归属、只列未完整提及的类型、不含 API 清单），并让质量/风格/可读性审计忽略该参考块；H2 补齐 38 个包归属并生成索引，`source_coverage` 达 58 包/721 单元/6015 API 全零缺口（移除存量缺口基线），`book_benchmark` 85.0/11 门禁/质量 problems 0、`check_book` 与 `artifact-check` 通过；印刷版 826→852 页（+3.1%，审阅重记 stability）。
- **Python 注释词法边界与 Rust 原始字符串/属性测试（plan-94）**：`ingest/languages/python.py` 的 `_rule_comments` 改用 `tokenize` 识别真实注释，字符串内 `#` 不再误判为规则注释；补 Rust 原始字符串/属性文档边界与 Python 注释测试；`plan-94` 结项。
- **参照表达与机制图示的成书方法立项（plan-130）**：新增 `docs/plan/narrative-diagram-method/design.md` 与 `plan.md`，确定 `NarrativePlan`/`DiagramSpec` 数据契约、短标题与图例表达标准、配置/模板/基线三层落点，以及 Commit 单章样张内部验收顺序；`plan-129` 的 LLM 复跑与盲评节点暂停，由本计划样张门槛接管。
- **语言分析器黄金锁与契约测试**：新增 `test_language_inventory_golden.py`、`fixtures/golden/*` 与 `java-rules` 夹具，锁定各语言 inventory 形状与事实种类；`test_scenarios_matrix` 覆盖六语言 digest；补登 `plan-87`～`plan-90` 真实树验收条目。
- **评估边界收敛（plan-118/plan-131）**：`plan-131` 不再另建评估集/基线，改为复用 `plan-118` 的语料、协议与确定性报告；读者失败与机制事实读数（标题/图类型/坐标密度/空壳图/重复摘录/机制关键词/分支分离/状态与跨文件调用覆盖）并入 `plan-118` 基准协议，`plan-131` 专注适配器事实抽取与生成接入。
- **最终复跑前置收口（`plan-132`）**：`book_benchmark.py` 的 `--work-root` 创建失败收束为 `ToolError`（退出码 2），非法书容器经 `try/except OSError` 清理后报 `ToolError`（退出码 2，消息指向目标目录），补回归测试；样例书模板迁至版本 8 后确定性重生成（仅本地工作区：`books/boltdb-source-code-analysis` 不在仓库内，报告在已忽略的 `data/tmp/benchmarks/plan132-boltdb-deterministic.json`，不可从干净检出复现），`book_score` 100、覆盖 100%、门禁 12/12（含沿用既有 `state/longform-report.json` 的 `longform_rounds`，非本次确定性生成）；该次确定性复跑未执行 LLM 生成、未经过 LLM 契约，因此未触发生成契约误拒，契约误拒结论依据 `test_lib_llm_contract.py`。
- **source_refs 严格判据兼容重实现（`plan-122`）**：`audit/source_refs.py` 支持根相对路径精确解析与唯一后缀匹配、重复基名/`mod.rs` 歧义、`SymbolClaim` 全词边界校验；`--json` 增加 `ambiguous`/失败级别字段与 `--failure-level advisory|normal|strict`；H2 修复过期坐标并建立符号/歧义基线，H2 `source_refs` normal 与基准 11/11 门禁通过，57 项回归测试通过。
- **H2 重生成兼容与质量整改（`plan-133`、`rf-431`、`rf-432`）**：修复工具链 `api_sections` 坐标清单无界膨胀（坐标 2632→1171）、`book_consistency` 生成块/跨章引用误判、`back_index`/`back_glossary` 对手工后记达标书重复追加（索引 7275→588、术语 1349→773 行）、`source_coverage` 存量缺口基线、`book_quality` 机制关键词门槛适用范围；H2 非破坏重生成并重建 Markdown/HTML/EPUB/PDF/印刷版，门禁 11/11，与 2026-12-16 快照对比 `book_score` 45.0→58.6、质量 problems 持平（1），行数/图注/引用/图数持平，句长/重复/长行不降；135 项相关测试通过。
- **内容缺口治理与重复摘录修复（`plan-134`、`rf-433`）**：新增通用只读 `audit/content_gaps.py` 按包/章节优先级报告覆盖缺口并定位重复围栏摘录（无书/仓专名，3 项测试）；H2 查询算法章删除重复 `Optimizer.java:78-92` 围栏并改为引用首处，重复摘录 1→0，质量 problems 0，门禁 11/11，产物重建并通过 `artifact-check`；覆盖缺口保持登记值不上升。
