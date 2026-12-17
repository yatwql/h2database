# 交付记录的位置

> 设计要点。范围、验收与事实位在 `docs/managements/plan.md` 的对应条目。

## 目标

`dist/` 回到「只有交付产物」：五份产物之外不再有记录文件；交付记录（正文摘要、产物尺寸、交付时间）改放 `state/`。

## 为什么不是 dist

`dist/` 在 `folder.md` 里的定义是「交付产物（生成物，gitignored）」，读者与下游只认那五份文件：
`release.py` 逐个列名取产物，快照按 `DIST_SUFFIXES`（`.md`、`.html`、`.pdf`、`.epub`）取文件。
交付记录是判据的证据，不是给人读的产物；dist 里另一份非产物文件是工具可用时的 `epubcheck.json`
（`render/epubcheck.py` 的读数），两者都不是产物。

## 为什么是 state

`state/` 是书级、机器维护、gitignore 的派生状态，`_config.state_path()` 是既有入口；
已有多份同类「记录」在那里（`source-inventory.json`、`toc-pages.json`、`print-calibration.json`）。

## 一处必须改的判据

`problems()` 现在用「dist 为空且没有记录」表示「还没有交付过」。记录搬进 `state/` 后会活过
`rm -rf dist`，这条判据必须改成只看 `delivered()`：没有产物就没有可判的东西，否则清一次 dist
会红出一串「交付记录里有 X，dist 里没有」。

## 边界

- 不动产物清单（`ARTIFACTS` 常量）、不动 `artifact_freshness` 在 `deliver` 里的位置。
- 记录的内容不变，只换路径与那句「还没交付过」的判据。
