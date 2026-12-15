# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **归档文档去除历史复盘痕迹**：`docs/archive/` 下 13 份文档清理了复盘、轮次、批次、Phase、试错/回退、相对时间等过程叙事与创建日期元数据，保留技术结论、状态事实与追踪编号。

- **测试覆盖到 100%（语句与分支）**：`app`、`lib`、`audit`、`other`、`core`、`manuscript`、`render`、`ingest` 八层全部到 100%，全量 `29810/29810` 语句、`10638/10638` 分支。补齐 `release.py` 缺变更日志时的 `ToolError` 捕获，删掉 `_mdfigures`、`figurequality`、`to_html`、`to_pdf` 的死分支；新增 `test_lib_coverage_edges`、`test_audit_coverage_edges`、`test_branch_edges` 及 render/app 的分支用例，`test-coverage.md` 与 `folder.md` 计数同步；覆盖率报告的红线下限回退值与打包默认对齐（90→88）。随后去掉为拿分支覆盖加的 `no branch` 抑制：`to_html` 的封面表与围栏收尾改为无死分支写法，`to_pdf` 复用首轮定位结果、`pdf_text_layer` 去掉恒真判断。

- **`make.py cover` 恢复文档契约**：跑完覆盖率量测后重新渲染 `docs/managements/test-coverage.md`（此前只量不渲染，`folder.md`／`testplan.md` 描述的两份输出只落了一份；失败时仍保留上一份报告，不覆盖）。

- **快照比对：先给答复，报告出来再看报告**：在快照屏按 Enter 比对时，先打印一行「正在比对 <标签>…（只比它承载的那一侧；手稿与产物都要量一遍，通常十几秒）」，量完之后才打开查看器，状态行带用时。查看器里放的是**落盘的那份报告**，不是控制台摘要——页数、密度、字体、版式结构这些对比节只在报告里。

- **小结首句的资格线与长句线明确分工**：`comprehension.summary_sentence_chars` 保持 70（首句不超过它才计入「首句结论率」），`[toolchain] long_sentence_chars` 保持 60（超过按长句计）。压成同值会让 9 章的首句结论率跌破记录值（第 10 章 61.7%→43.3%），因为它们是两条不同用途的线：一条判「这句话够不够短、能不能当结论」，一条量「这段文字里有多少长句」。两处并列写进 `_note` 与手册，不再当成矛盾。

- **TUI 首页的源码行带上更新日**：`源码 /path (2.5.259-SNAPSHOT · 更新 2026-12-14)`。日期读 `state/source-inventory.json` 的 `updated_at`（digest 运行时记下），旧清单没有该字段时退回清单文件 mtime，不再问 git（同一仓库里工具链自身的提交会把它顶成当天）；按路径在进程内缓存，首页重绘不重复取。有它才能一眼看出「这本书描述的是上周的树」。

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
