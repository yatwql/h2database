# plan-134：存量书内容缺口治理通用能力与 H2 存量整改

> 版本：v0.10-dev

**状态**：已完成。

## 定位与边界

通用技术方案，不改 H2 专用代码、不靠降低阈值掩盖问题：

- **工具链通用能力**：缺口按包/单元/API/章节归属生成可操作清单与优先级，定位重复摘录、一致性缺口，支持整改前后全维度回归；不含任何具体书/仓专名。
- **书域内容整改**：仅 `books/h2-source-code-analysis/manuscript/` 的内容补全/去重与经审阅的 `books/h2-source-code-analysis/baselines/` 记录；配置与门槛保持审慎，不静默放宽。
- **来源事实**：源码与手稿基线对照见 `data/tmp/plan134/gaps.json`、`data/tmp/plan134/package-gaps.tsv`；整改前快照对比见 `data/tmp/plan128-regen/quality-comparison.md`。

## 缺口清单（当前 H2）

- 覆盖缺口：38/58 包未覆盖，440/721 单元、4007/6015 API 缺正文证据；未归属章节的缺口 2027 项（包/单元/API 合计）。
- 按缺口优先级（API 数×100 + 单元数×10 + 行数/100）：`org.h2.value` 27465（ch6-1）、`org.h2.command.ddl` 25952（ch7）、`org.h2.table` 21984（ch8）、`org.h2.util` 21094（ch10）、`org.h2.mvstore.db` 20889（未归属）、`org.h2.expression.condition` 19715（未归属）、`org.h2.jdbc` 18523（ch11-12）、`org.h2.engine` 15389（ch1-2）、`org.h2.expression` 13678（ch7）、`org.h2.command.query` 12441（未归属）。
- 按章节归属缺口：未归属 2027、ch7 634、ch6-1 419、ch11-12 285、ch10 274、ch8 266、ch1-2 159、ch3 158、ch6-3 91、ch6-2 85、ch4-5 39、ch9 10。
- 其他缺口：`duplicate_excerpts=1`（`ch6-3` 查询算法章第 24-41 与 198-215 行 同一 `Optimizer.java:78-92` 摘录重复）；机制关键词覆盖仅作为 legacy 不适用记录，不调低公共默认；行数/句数微差（-18/-1）在整改回归中一并核对。

## 预计改动范围

1. 工具链新增通用缺口报告/回归（`src/python/audit/`、测试），不绑定具体书。
2. H2 书域：先补未归属包与高优先包（分批，每批更新覆盖基线/证据），去重查询算法章重复摘录，再逐步补其余包。
3. 每批用统一质量报表比较 `book_score`、门禁、覆盖、行数/句数/重复、图表与全部产物，确认质量不下降后提交。

## 验收

- 通用工具对任意书输出缺口清单与重复摘录位置，测试通过且无书/仓专名；
- H2 覆盖缺口只降不升，`duplicate_excerpts` 归零；
- 与 `2026-12-16` 快照及前版验收结果全维度不回归，门禁 11/11 保持，全部产物重新验证；
- 通用工具链改动与 H2 书域改动分域提交。

## 证据

- 新增通用 `audit/content_gaps.py`：只读汇总 `source_coverage` 缺口并按包/章节优先级排序、定位重复围栏摘录；`test_audit_content_gaps.py` 3 项 + `test_audit_book_quality.py` 31 项通过；模块已登记 `lib/_entries.py` 与文件夹地图。
- H2 书域：按缺口报告定位并修复重复源码摘录（查询算法章第二次重复的 `Optimizer.java:78-92` 围栏改为回到首处引用），重复摘录 1→0；覆盖缺口计数保持 38 包/440 单元/4007 API 不上升；覆盖缺口后续内容补全仍由未关闭问题跟踪。
- 复核：`book_benchmark` 11/11、质量 problems 0（快照基线为 1 项重复）；`artifact-check` 在产物重建后通过；架构/脚本契约/文档漂移/文件夹地图/计划覆盖/归档布局门禁通过。
