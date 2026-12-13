# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.9-dev]

- **交付记录移出 `dist/`**：`render/artifact_manifest.py` 把正文摘要与产物尺寸写进 `state/artifacts.json`，`dist/` 只剩五份产物（工具可用时另有 `epubcheck.json`）。「还没交付过」的判据改成只看 `delivered()`：记录活在 `state/`、会活过 `rm -rf dist`，再拿记录去判缺产物就会红出一串「交付记录里有 X，dist 里没有」。`plan-68`。

- **覆盖率欠账结项**：`plan-64` 列的 18 个低于门槛的文件全部到线，`make.py cover` 的逐文件下限转 PASS。四个只有 CLI 的工具把判定逻辑提成纯函数、`main()` 只留参数与打印，`figure_provenance` 由 80% 到 100%（五条 action 出口、台账形状的拒绝、源码树索引与候选判定的边界分支各有用例）；计划外的 8 个文件同法补齐。`fence_ids` 89.9%、`pdf_part_scale` 86.7% 记进基线，按各自的数棘轮。默认 `make.py cover` 的棘轮仍报 10 条 `< baseline`——基线是 `--full` 记的，默认只跑快档（`rf-364`，另案）。
- **`TJ` 数组里的页眉标记从未被剥离**：判据先是 `not hasattr(item, "get_object")`（对每个操作数都为真），后是按类型认却漏了 pikepdf 解 PDF real 得到的 `Decimal`（`bytes(Decimal("-0.5"))` 抛 `TypeError`，`to_pdf` 的调用点无守卫，带小数的 `TJ` 调整会让整次交付崩掉）。改成把 pikepdf 能给出的标量全列上，`TJ` 数组的逐项改写由此真正生效（`rf-365`）。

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
