# 与快照比对 · 计划

> 状态：已完成（`docs/managements/plan.md` 的 plan-72，已进「已完成」表）。

1. `core/snapshot_compare.py`：由快照的 `kind`（成对）与 `holds`（单边）决定比哪一侧（手稿／产物／两侧），
   复用 `audit/compare.py` 的量测与 `make.py compare` 的落盘，不另写一份读数。
2. 动作表加 `compare-snapshot`，参数是快照标签（`--snapshot-label`）；CLI 直接可用。
3. TUI：快照屏里 Enter 比对选中的一行，报告进入可上下滚动的查看器；核心只给正文，滚动是 TUI 的事。
4. Web：`POST /api/snapshots/compare`，页面里显示整份报告并提供报告文件路径。
5. 用例：手稿快照只出手稿读数、产物快照只出产物读数、成对快照两侧都有、报告文件落盘且可重跑覆盖、
   快照不存在时明确拒绝。

> 顺序：先 1–2，再 3、4（互不依赖）。
