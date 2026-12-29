# 当前书籍按打包默认重建（plan-113）

> **状态：已完成**——当前书可按打包默认重建为占位书，只保留书名、目录名、源码仓库/路径、语言与 `srcref/` 克隆；失败回滚原书。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**当前书籍按打包默认重建的设计与判据**——保留书身份与源码克隆，其余回打包默认并支持回滚。

## 现状

书籍需要一条从干净的打包默认重新开始的入口：已有书经过多次配置调整、章节规划与手稿生成后，作者可能希望保留书名、目录名和源码仓库，其他配置、模板、语言包、基线、章节映射与占位稿全部回到打包默认，再由 TUI `1-1` 用 LLM 生成一本新书。手工删除目录会丢失 `srcref/` 克隆与书身份，也没有失败回滚。

## 动作

- 新增 `src/python/core/rebuild_book.py`：
  - `rebuild_book(root, force=False)` 校验 `root` 是当前活动书籍且 `force=True`，否则以 `RebuildError` 拒绝；
  - 保留书名、书目录名、`[sources].repo`、`[sources].src_main` 与 `[sources].languages`（从有效配置读取并写回 `book.toml`），保留 `srcref/` 克隆（先移到同级安全位置，成功放到新书布局的 `srcref/`）；
  - 删除其余书籍内容并用 `core/scaffold.scaffold` 从打包默认重建：配置、模板、语言包、基线种子、`book.toml` 模板与章节映射、占位手稿、版本 0.1 与当前 `template_version`；不写 `.github` 工作流，不触碰 `books/.active`；
  - 重建中途任何异常都清理半成品、恢复旧书与 `srcref/` 克隆；成功后刷新活动配置，`actions._fresh_placeholder_book()` 为真；
  - `action(force=False)` 返回 `(exit_code, text)`，摘要列出保留字段、路径与下一步 `1-1`（`analyze-llm`）；`main()` 提供独立 `--force`/`--json` 入口。
- 在 `core/scaffold.py` 增加 `set_languages(book_root, languages)`，按原值写回 `[sources].languages`。
- 接入 `rebuild-book` 动作：
  - `core/actions.py` 的 `ACTIONS`/`DISPATCH` 与分发分支转发 `force`；
  - `app/cli.py` 允许 `--force` 并传给动作，未带 `--force` 由核心拒绝并给出清晰错误；
  - `core/menu.py` 在书籍管理屏增加 `("5", "rebuild-book", "重建当前书籍（保留书名/目录/源码，刷新配置与占位稿）")`，字母别名 `b`，并登记确认文案与破坏性确认集合（默认否）；
  - `app/tui.py` 的 `handle` 对 `rebuild-book` 先确认（`[y/N]` 默认否），确认后以 `force=True` 运行；
  - `app/web.py` 的页面在 `rebuild-book` 点击时先 `confirm` 并随 `/api/run` 发送 `force: true`，`_post_run` 转发 `force`；路由集合不变。
- 文档与台账：登记本主题与 `plan-113`，更新 `folder.md`、`technical.md`、`testplan.md`、`DESIGN-TUI.md`、`DESIGN-WEB.md`、CLI/TUI/Web/新书/配置手册与 `changelog.md`。

## 验收

- 保留字段通过断言：书名、目录名、`[sources].repo`/`src_main`/`languages` 与 `srcref/` 克隆内容不变（仓库 URL 与本地路径两种形态）。
- 刷新结果通过断言：自定义文件/配置/章节/状态清单与基线被清除；配置、模板、语言包与基线种子来自打包默认；手稿含 `scaffold:placeholder`、版本为 0.1、`template_version` 为当前值；无 `source-inventory.json`；`actions._fresh_placeholder_book()` 为真。
- 拒绝与回滚：未带 `force` 拒绝且原书不动；非当前书拒绝且目标不动；模拟中途失败后旧 `book.toml`、自定义文件、状态清单与 `srcref/` 克隆恢复，半成品被清除。
- 渠道接线：CLI `rebuild-book --force` 传递开关；TUI 书籍管理屏第 5 行需确认且确认后 `force=True`；Web 页面有确认与 `force` 转发；`rebuild-book` 进入动作表与分发；相关测试、`ruff`、`file_length`、`check_architecture`、`doc_drift`、`plan_coverage` 等门禁通过。

## 事实位

`docs/archive/v0.10/rebuild-book/`；实现见 `src/python/core/rebuild_book.py`、`src/python/core/scaffold.py`、`src/python/core/actions.py`、`src/python/app/cli.py`、`src/python/app/tui.py`、`src/python/app/web.py`、`src/python/core/menu.py`；测试见 `src/test/test_core_rebuild_book.py`。
