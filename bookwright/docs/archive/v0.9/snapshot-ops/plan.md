# 快照管理 · 计划

> 状态：已完成（`docs/managements/plan.md` 的 plan-71，已进「已完成」表）。

1. `core/snapshots.py`：列、建手稿、建产物、成对、删除（进 `.trash`）。只读 `manuscript/snapshot.py`
   的既有能力，不复制它的哈希与 manifest 逻辑。回收站的列／恢复／清空同在这一层。
2. `core/actions.py` 加动作，`app/cli.py` 走同一张表；`--force` 覆盖同名、`--suffix` 另起名。
3. TUI 新屏：列快照，行内可建／删，删除走确认；回收站单独一屏（恢复 / 清空）。
4. Web：`GET /api/snapshots` 列表，`POST /api/snapshots` 建，`POST /api/snapshots/delete` 删，
   `GET /api/snapshots/trash`、`POST /api/snapshots/restore`、`POST /api/snapshots/empty-trash`。
5. 用例覆盖：成对、单边、同名覆盖、删除进 `.trash`、非交互不阻塞。

> 顺序：先 1–2（基础与 CLI），再 3、4（两个界面互不依赖，可并行）。
