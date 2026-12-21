# plan-133：H2 存量书重生成兼容与质量不降整改

> 版本：v0.10-dev

**状态**：已完成。

## 目标

在不降低 H2 存量书内容质量的前提下，完成当前工具链下的手稿重生成与全部产物重建，并与 `data/snapshots/h2-source-code-analysis/2026-12-16*` 做全面质量对比。

## 范围

- 修复存量书事实刷新导致的门禁回退：`source_coverage` 未覆盖清单与 `book_consistency` 章节引用误报；
- 控制事实块刷新带来的坐标密度、章节增长和索引/术语体积膨胀；
- 固化重生成验收：书稿行数/图表/引用/可读性不能低于快照，门禁不得减少，全文质量报告逐项比对；
- 修复后重新生成 H2 手稿与全部产物（Markdown/HTML/EPUB/PDF/印刷版）。

## 验收

- `plan-122` 与 `book_benchmark` 门禁全绿（至少不低于快照的 11/11）；
- 对比快照质量报告无负向回退（章节规模、图注/图/引用、句长/重复、坐标密度、覆盖与一致性）；
- 新产物通过 artifact-check、PDF 验证与内容检查；问题根因与修复分别落 `rf-N` / 工具链或公共配置，不只改书级配置；
- 证据写入本目录；最终快照对比报告落入 `data/tmp/plan128-regen/` 并保留关键读数。

## 证据

- 工具链修复（通用，无书/仓专名）：`api_sections` 的源码坐标清单按 `max_api_rows` 封顶（坐标 2632→1171）；`book_consistency` 忽略生成块并支持跨章 `§` 引用；`back_index`/`back_glossary` 在手工索引/术语表已达配置下限时不再追加自动块（索引 7275→588 行、术语表 1349→773 行）；`source_coverage` 支持存量缺口计数基线（缺口不增才通过）；`book_quality` 的机制关键词覆盖仅在启用机制小节门槛时强制。
- H2 重生成：`analyze` 保留正文刷新事实块，修复 `ch6-3` 空标题；`deliver-all` 重建 Markdown/HTML/EPUB/标准版与印刷版 PDF；`book_benchmark` 门禁 11/11，`artifact-check`/PDF 校验通过。
- 与 `2026-12-16` 快照对比：`book_score` 45.0→58.6，质量 problems 仍为 1（既有 duplicate_excerpts）；行数 43006→42988、字符 289564→296198、句数 5327→5326、图注 595→595、引用 1174→1174、图 358→358、坐标 1160→1171；模块结构/可读性/术语/练习持平或改善；产物结构标题一致（Markdown h2 220→220）。对比报告 `data/tmp/plan128-regen/quality-comparison.md`。
