# 版本化模板同步（plan-112）

> **状态：已完成**——打包默认模板包带显式版本；新书脚手架记录当前版本，既有书可用 `bookctl sync-templates` 或 `core/template_sync.py` 预览并保守补齐缺失默认项。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**既有书版本化模板同步的设计与判据**——保守补齐默认项、幂等与强制覆盖边界。

## 现状

打包默认包（`lib/_defaults/`）没有版本号，书里也不记录已应用的默认包版本；新书由脚手架生成时可继承当前默认，既有书在默认键、叙述模板、语言包或基线种子新增后只能由人工比对补齐。`book.toml` 与配置 JSON 中还混有书自己的 sources、paths、logging、budgets、阈值、术语与自定义值，任何同步都必须保留这些事实。

## 动作

- 版本事实源：`lib/_defaults/template-version.json` 的 `version`（正整数），由 `lib/_config_load.template_version()` 读取并通过 `_config.template_version()` 暴露；`_defaults/book.toml.tmpl` 在 `[toolchain]` 写入 `template_version = {template_version}`，脚手架生成新书时填入当前版本；`config-schema.json` 登记 `toolchain.template_version`（读者 `core/template_sync.py`）。
- 同步模块：`core/template_sync.py` 只依赖 `core`/`lib`，提供 `sync_book()`、`render_summary()`、`main()`（`--check` / `--dry-run` / `--force` / `--json`）与 `TEMPLATE_VERSION` 惰性属性。路径经 `_config.Config` 的 `config_dir`、`template_path()`、`language_dir`、`baseline_dir()`、`book_toml` 解析，容器书目标落在 `meta/config`、`meta/templates`，树布局落在树级配置目录。
- 保守合并：`base.json` / `style.json` 递归补缺失键，现有值（含 sources、paths、logging、budgets、阈值、术语、limits 与自定义键）不覆盖；`book.toml` 已声明的键不复制进 JSON，避免同一键在两个文件登记。`templates.toml` 文本插入缺失键并保留注释与自定义值，报告与打包默认不同的覆盖键；缺失文件复制打包文本。`language/<code>.json` 补缺失键并保留现有键。`baselines/` 从打包 `baselines/manifest.json` 只补缺失种子文件，已有种子永不覆盖。`book.toml` 只增改 `[toolchain] template_version`，注释、布局、章节、sources 及其它键不动。
- 状态与模式：缺失 `template_version` 视为版本 0/过期；正常同步写入安全新增并更新版本，第二次运行为无变更 no-op；`--check` / `--dry-run` 不写盘并报告过期状态与计划变更（`--check` 过期退出 1）；`--force` 额外用打包默认覆盖 `templates.toml` 与语言包中由打包默认管理的键（保留书独有的键、配置与已有基线），不删除章节/sources/配置。输入先全部解析校验，损坏或缺失的必需文件报明确错误且不留下半写状态。
- 动作接入：`core/actions.py` 的 `ACTIONS` / `DISPATCH` 注册 `sync-templates`（参数 `force` 透传），CLI 允许 `--force`，TUI 配置屏第 6 项与 Web 同名按钮自动出现，Web `/api/run` 透传 `force`；模块本身登记为 `core/template_sync.py` 独立入口。
- 测试与文档：新增 `src/test/test_core_template_sync.py`；登记模块与测试到 `folder.md`，更新 `technical.md`、`testplan.md` 配置结构说明、`how-to-use-cli.md`、`how-to-config.md`、`how-to-new-book.md`、`DESIGN-TUI.md` 与 `changelog.md`。

## 验收

过期夹具书同步后补齐打包默认新增的 base/style/templates/language 键与缺失基线种子、版本升到当前值，书自己的 sources/paths/logging/budgets/阈值/术语/limits/自定义模板/章节内容保持逐字不变；第二次同步为无写入 no-op；`--check`/`--dry-run` 不写盘且报告过期与变更；`--force` 仅覆盖默认管理的模板/语言包键并保留书独有键、配置与基线；损坏或缺失配置错误路径清晰且无半写；新 scaffold 书带当前 `template_version` 并通过 `config_schema`、`style_schema`、`manuscript/baselines.py --check` 与 `audit/crossrefs.py`；动作分发与 CLI/Web/TUI 接线测试通过。

## 事实位

`docs/archive/v0.10/template-sync/`；实现见 `src/python/lib/_defaults/template-version.json`、`src/python/lib/_config_load.py`、`src/python/core/template_sync.py`、`src/python/core/scaffold.py`、`src/python/core/actions.py`、`src/python/app/cli.py`、`src/python/app/web.py`、`src/python/core/menu.py`；测试见 `src/test/test_core_template_sync.py`。
