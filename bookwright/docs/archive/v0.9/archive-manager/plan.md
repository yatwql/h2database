# 归档副本 · 计划

> 状态：已完成（`docs/managements/plan.md` 的 plan-73，已进「已完成」表）。

1. `lib/_archive.py`：策略（目录、保留天数）、日期目录走读、清单记录、移进 `.trash`。写方
   `manuscript/archive.py` 与它共用同一份策略与走读，不各写一遍。
2. `core/archives.py`：`list_archives()`／`delete(date)`／`trash()`，判断与措辞都在这一层。
3. 动作表 `core/actions.py` 加 `archive-list`／`archive-delete`（后者吃 `date`），
   `app/cli.py` 加 `--archive-date`；`bookctl archive-list` 即可用。
4. TUI：书架屏加第 4 行「归档副本：列 / 删」，新屏一日期一行，`x` 把光标那一行移进回收站（先问一次）。
5. Web：`GET /api/archives`、`POST /api/archives/delete`，页面上「创建/删除」两张小表。
6. 用例：清单内容与大小、`.trash` 不算日期目录、删除移而不删、日期不存在要报错而不是静默。

> 顺序：1–3（基础与 CLI）→ 4、5（两界面互不依赖）→ 6 与文档。
