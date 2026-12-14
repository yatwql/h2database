# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **快照比对：先给答复，报告出来再看报告**：在快照屏按 Enter 比对时，先打印一行「正在比对 <标签>…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）」，量完之后才打开查看器，状态行带用时。查看器里放的是**落盘的那份报告**，不是控制台摘要——页数、密度、字体、版式结构这些对比节只在报告里。

- **小结首句的资格线与长句线明确分工**：`comprehension.summary_sentence_chars` 保持 70（首句不超过它才计入「首句结论率」），`[toolchain] long_sentence_chars` 保持 60（超过按长句计）。压成同值会让 9 章的首句结论率跌破记录值（第 10 章 61.7%→43.3%），因为它们是两条不同用途的线：一条判「这句话够不够短、能不能当结论」，一条量「这段文字里有多少长句」。两处并列写进 `_note` 与手册，不再当成矛盾。

- **TUI 首页的源码行带上更新日**：`源码 /path (2.5.259-SNAPSHOT · 更新 2026-12-14)`。日期取这棵树最新一次提交（checkout 的编辑时间，不是 clone 时间），不是 git 仓时退回目录 mtime；按路径在进程内缓存，首页重绘不重复取。有它才能一眼看出「这本书描述的是上周的树」。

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
