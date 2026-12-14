# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **快照比对：先给答复，报告出来再看报告**：在快照屏按 Enter 比对时，先打印一行「正在比对 <标签>…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）」，量完之后才打开查看器，状态行带用时。查看器里放的是**落盘的那份报告**，不是控制台摘要——页数、密度、字体、版式结构这些对比节只在报告里。

- **小结首句的字数上限与长句线取同一个数**：`comprehension.summary_sentence_chars` 由 70 降为 60，与 `[toolchain] long_sentence_chars` 一致——一句话要么够短、能当结论句，要么就该按长句算，不留 10 字的灰区。代价是附录 A 的「首句结论率」由 70% 变 64%（那两句本来就超过 60 字，按长句计更符合口径）；门禁两处仍绿。

当前其余没有未归档的变更：已完成的内容随其台账行迁进 [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md)，发布时按 `TOOL_VERSION` 从归档汇编本版变更段。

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
