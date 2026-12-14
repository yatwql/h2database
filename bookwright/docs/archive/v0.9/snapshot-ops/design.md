# 快照管理：列、建、删

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：本主题的读数出处；动作与验收见同目录的 `plan.md`

**实测**：`data/snapshots/<书>/` 下现在有 15 个目录（7 对 + 1 个只有产物的早期快照），
全部靠 `make.py snapshot` 一次成对生成：手稿目录与产物目录各一份 manifest，互为
`companions`，共享一个 `batch` 块。`manuscript/snapshot.py` 具备 import／import-artifacts／
link／verify／list／diff／adopt，**没有删除**；同名标签硬拒绝（`snapshot already exists`）。
三处入口 `app/cli.py`（动作表 `core/actions.ACTIONS`）、`app/tui.py`（`core/menu.py` 的屏幕）、
`app/web.py`（`GET /`、`/api/books`、`/api/status`、`POST /api/run`）都没有快照入口。

**判据**：三处入口都能列出当前书的快照并显示「成对／单边」与「手稿与产物是否同批」；
能只建手稿、只建产物、成对建；同名标签可覆盖（交互确认，或 CLI `--force`）；删除只把目录
移进 `data/snapshots/.trash/<标签>-<时间>/`，不留半删状态；非交互环境不阻塞。
