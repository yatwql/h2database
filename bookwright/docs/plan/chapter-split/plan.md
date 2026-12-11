# 拆开 ch9-10：实施计划

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：本主题的动作与验收；台账条目是 `plan-60`

## 现状

`ch9-10-persistence-locking.md` 6,219 行，全书最长（次长 4,913）。坐标 6.8／千行、符号
19.5／千行，`evidence` 的下限是 6.5／16.5——两个读数都贴线，说明篇幅不是靠源码证据撑起来的。
两半主题（Buffer／PageStore／MVStore 与 RowLock／TableLock）在正文里本来不相交。

## 动作

1. 定分界：持久化引擎（写路径、页存储、MVStore）与锁实现（行锁、表锁、并发控制）。
2. 按现有 `###` 小节一分为二，两章各自补导读与小结（不要让读者靠上一章的开头过渡）。
3. 图号按新章重排；围栏 id 跟注释走，`figure-manifest` 与 `fence_ids` 同步。
4. 补证据：两章各自过 `evidence` 的全书下限，不足处补 `file:line`。

## 验收

- `evidence.py` 两章的符号与坐标密度不低于改前；
- `content_contract`、`captions`、`figures`、`crossrefs`、`figure_ids` 全绿；
- 两版 PDF 页数与 `state/pdf-part-scale.json` 的读数记录在完成行里。

## 前置

无。与 `plan-59` 不冲突：那个改版式，这个改章节结构。

## 事实位

`books/<书标识>/meta/book.toml [chapters]`、`books/<书标识>/manuscript/`、`audit/evidence.py`、
`baselines/code-density.json`、`baselines/figure-*`。
