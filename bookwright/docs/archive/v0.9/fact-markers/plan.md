# 事实块标记 · 计划

> 状态：已完成（`docs/managements/plan.md` 的 plan-74）。

1. `actions.analyze(markers=True)` → `chapters.py --insert-markers`（**预览**，不带 `--apply`）。
2. 动作表加 `analyze-markers`，`ANALYZE_ACTIONS` 一并收录；源码屏第 4 行「预览事实块标记怎么补」一度加上，标记一次补齐后**撤掉该行**——`1-1` 的报文已点名缺标记的章，低频动作留在 CLI。
3. 手册与设计文档补这一行与 CLI 的 `--insert-markers --apply --block/--at` 用法。
4. 用例：动作落到 `chapters.py --insert-markers`（不带 `--apply`）、源码屏四行与字母。

> 写入仍是逐章、逐块的人的决定：附录里插 `packages` 这类块没有意义，工具只负责把落点算给人看。
