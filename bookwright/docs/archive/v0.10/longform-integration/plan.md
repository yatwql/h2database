# 长文审稿修复接入 LLM 生成后置流程与三渠道入口（plan-117）

> **状态：已完成**——LLM 模式 1-1（`analyze-llm`）与 1-3（`replan-chapters`）在成功生成/重写章节后自动跑有界长文审稿与修复编排（只读报告 `state/longform-report.json`），输出追加 `LLM 长文审稿：…` 摘要与报告路径；`book.toml [llm]` 新增 `longform_review`（默认 `true`）与 `longform_rounds`（默认 `1`，限制 1–3），缺键旧书走默认值；新增独立 `longform-review` 动作（CLI、TUI 质量屏第 3 行（7-3）、Web 动作按钮），确定性模式（1-2、`analyze-refresh`、`analyze-markers`）不触发；长文失败非致命、不改生成动作返回码；配置登记表与模板包版本 5 同步。真实 provider 的长文复跑读数已由 plan-118 补记（自动触发、无需兜底，6 任务/24 调用/94 findings/0 errors）；人工抽检仍待补。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**长文审稿后置流程与三渠道入口的设计与判据**——生成后自动有界只读审稿与独立入口。

## 现状

plan-116 已落地 `core/longform_rounds.py`（证据上下文缝、契约校验、三视角逐字引用审校、有界修复与确定性只读报告），但只能作为独立脚本运行；`actions.analyze(use_llm=True)` 与 `actions.replan_chapters()` 生成/重写章节后不会自动审稿，成本与轮数也没有书级开关；CLI/TUI/Web 没有独立的长文审稿入口。生成动作已完成时才追加审稿，审稿失败不能反过来把一次成功生成判成失败。

## 动作

- **生成后置审稿编排**（`core/actions.py`、`core/ingest_report.py`、`core/longform_rounds.py`）：`analyze` 在 `use_llm=True` 且 `ingest/chapters.py` 报告已写入章节、且本次不是占位书封面失败时，与 `replan_chapters` 在章节重写成功后调用 `ingest_report.after_ingest`；后者读取 `book.toml [llm].longform_review`（缺键默认 `true`）与 `longform_rounds`（缺键默认 `1`，钳到 `MAX_ROUNDS=3`），经 `longform_rounds.post_generation_files` 取前 `POST_CHAPTER_LIMIT=3` 个现有章节、`run_rounds(..., max_tasks=POST_TASK_LIMIT=6, max_per_chapter=POST_TASKS_PER_CHAPTER=3)` 仅审 `architecture`/`flows`/`tradeoffs` 任务（每章最多 3 个，跨章轮转取满 6 个），写完确定性只读报告后把 `LLM 长文审稿：N 章，X 发现，修复 Y，Z 次调用（只读报告，不改手稿）` 与报告路径追加到动作输出；无章节、开关关闭或模型/证据不可用时干净提示，异常全部捕获且不改变生成动作的返回码；不写手稿、基线或门禁结论。
- **配置与模板**（`lib/_config.py`、`lib/_defaults/book.toml.tmpl`、`lib/_defaults/config-schema.json`、`lib/_defaults/template-version.json`）：`Config.llm_longform_review()`/`Config.llm_longform_rounds()` 读取书级开关并在缺键时给出安全默认；两个键登记到配置表并写进新书模板；打包模板版本从 4 升到 5，既有书缺键仍按默认工作（`sync-templates` 只更新 `template_version`）。
- **三渠道独立入口**（`core/actions.py`、`core/menu.py`、`app/cli.py`/`app/tui.py`/`app/web.py` 共用动作表）：新增 `longform-review` 动作（`LLM_ACTIONS`，计入用量），CLI `bookctl longform-review`、TUI 质量屏第 3 行（7-3）、Web 动作按钮都可触发同一有界只读审稿；`analyze-llm` 与 `replan-chapters` 本身就是三渠道共用的动作，因此自动后置审稿在三个入口同时生效，确定性动作不受影响。
- **测试与文档**：扩展 `test_core_actions_dispatch.py`（1-1 占位/确认路径、1-3、确定性不触发、开关与轮数、失败非致命、独立动作）、`test_core_longform_rounds.py`（有界章节/任务上限与报告落盘）、`test_audit_config_schema.py`/`test_core_scaffold_branches.py`/`test_core_template_sync.py`（登记、模板默认、版本 5）与 CLI/TUI/Web/菜单测试；同步 `technical.md`、`testplan.md`、`folder.md`、`changelog.md` 与配置/CLI/TUI/Web 手册。

## 验收

- `analyze(use_llm=True)` 的新书占位与旧书确认重写路径、`replan_chapters()` 均在章节写入后调用一次有界长文审稿，传入生成后的章节文件名（前 3 章）、默认轮数 1；确定性 `analyze`、`analyze-refresh`、`analyze-markers` 不调用。
- `book.toml [llm].longform_review=false` 跳过并说明；`longform_rounds` 缺键为 1、可配置为 2、超过 3 钳到 3；缺少两个键的旧书默认开启 1 轮。
- 长文审稿抛 `LLMError`/`ToolError`/运行时异常时动作退出码仍以生成与体量结论为准，输出含 `LLM 长文审稿：未完成…`；报告与摘要包含章节数、发现数、修复数、调用数与 `state/longform-report.json` 路径；手稿与基线字节不变。
- `longform-review` 出现在 CLI/TUI 质量屏/Web 按钮与动作表，独立运行返回报告摘要；TUI/Web/CLI 渠道测试覆盖。
- 聚焦测试、`ruff`、`check_architecture --json`、`plan_coverage`、`doc_drift`、`doc_registry`、`gate_trace`、`traces`、`script_contract`、`web_routes`、`file_length --json` 通过；未提交、活动 boltdb 书未重生成。

## 事实位

`docs/archive/v0.10/longform-integration/`；实现见 `src/python/core/actions.py`、`src/python/core/ingest_report.py`、`src/python/core/longform_rounds.py`、`src/python/core/menu.py`、`src/python/lib/_config.py`、`src/python/lib/_defaults/book.toml.tmpl` 与 `src/python/lib/_defaults/config-schema.json`；测试见 `src/test/test_core_longform_integration.py`、`src/test/test_core_actions_dispatch.py`、`src/test/test_core_longform_rounds.py`、`src/test/test_audit_config_schema.py`、`src/test/test_core_scaffold_branches.py`、`src/test/test_core_template_sync.py`、`src/test/test_app_cli_flags.py`、`src/test/test_app_tui_interaction.py`、`src/test/test_app_web.py` 与 `src/test/test_core_menu.py`；文档见 `docs/managements/technical.md`、`docs/managements/testplan.md`、`docs/managements/folder.md`、`docs/manuals/how-to-config.md`、`docs/manuals/how-to-use-cli.md`、`docs/manuals/how-to-use-tui.md`、`docs/manuals/how-to-use-web.md`、`docs/manuals/scripts-and-reference.md`、`docs/managements/changelog.md` 与 `docs/managements/plan.md`。
