# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **plan-154 立项**：针对整书盲评 62.1/67.4，登记单一事实源、语义契约、结构呈现、整书门禁四批整改计划并同步相关任务前置与验收。
- **plan-153 M5 固定语料矩阵扩充**：固定清单统一收入多语言确定性夹具（`generate: deterministic`）与只读书/真实树（`generate: none`），manifest 条目可声明 `generate` 覆盖默认模式且书条目只允许 `none`；14 条目两次 `book_eval` 均一致且 `outcome=ok`，避免分清单人工拼接并保持 `books/` 零写入。
- **测试隔离强约束**：`conftest` 会话快照覆盖整个 `books/` 树，禁止测试/脚手架/回放在 `books/` 创建临时书；硬性规则与 `testplan.md` 同步。
- **plan-135/152 摘录上限与去重修复**：源码摘录遵守 16 行上限并按符号身份去重，离线整书 `narrative_ratio` 0.431→0.474、最低章 0.368→0.418；plan-153 M5 多语言确定性核对 6/6 一致。

- **M1 统一离线评估入口**：新增 `core/book_eval.py`，按固定语料 manifest 两次确定性运行并比对 metrics/gates，校验语言黄金夹具与 LLM 用量零变化，报告落盘 `data/tmp/eval/`；固定语料 BoltDB + Caddy 两次一致（`outcome=ok`），source 条目使用隔离容器树，语言黄金夹具与 LLM 用量零变化校验通过。
- **生成器确定性回归修复**：Java 注释不变量坐标锚到规则词行；合并章节文件路径总数统一按 outline 章节口径；
- **生成器围栏命名空间修复**：`api_sections` 生成的索引围栏 id 改用文件 `chapter_key`，多章同文件重跑不再产生失效 id。
- **H2 配置清理**：删除遗留的 `[sources].version` 显式覆盖与附录数字编号，补齐模板中的展示标题、运行页眉、长文审稿和 LLM 任务契约；`_book_versions` 改为按树根解析 `pom_root`/`src_main`，从 `pom.xml` 读取 `2.6.269-SNAPSHOT`。
- **测试套件梳理**：重分 legacy 测试的 layer 标签、把不依赖真实工具的 to_epub 用例移回快档，移除 fast 套件对真实 Chromium/pandoc 的隐式依赖，并修正测试文件说明与 `folder.md` 描述。
- **配置同步与模板对齐**：H2/BoltDB 模板版本升至 10；补齐两书 `style.json` 缺失默认键，树级 `data/config/style.json` 与 H2 本地配置对齐，`data/templates/templates.toml` 对齐打包默认文案。
- **H2 重建与快照**：H2 重新生成并校验全部产物（MD/HTML/EPUB/PDF/印刷 PDF），刷新 2026-12-28 成对快照与逐章薄节/长句比基线；BoltDB 同步模板缺失配置。
- **台账与迭代计划状态清理**：`plan.md`、`review-findings.md` 与 `docs/plan/` 删除旧轮次评分、历史复盘与已归档流程痕迹，只保留当前状态、剩余任务与最新验收口径；`folder.md` 补登 `general-pipeline/plan.md`。
- **超长函数棘轮回归修复**：拆分 `paid_gate.py`、`chapter_sections.py`、`design_behavior.py`、`design_causal.py`、`design_choice.py`、`design_rationale.py` 的超长函数至阈值内，恢复 `file_length` 基线棘轮。
- **文档口径与结构对齐**：testplan、requirements、technical、benchmark-rubric、folder、DESIGN-TUI、archive/README 与各手册按代码实际行为校正；拆分超长模块并同步文件夹地图与基线；台账与计划状态更新为最新。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
- [`archived_changelog.0.7.md`](../archive/v0.7/archived_changelog.0.7.md) — 0.7
- [`archived_changelog.0.8.md`](../archive/v0.8/archived_changelog.0.8.md) — 0.8
- [`archived_changelog.0.9.md`](../archive/v0.9/archived_changelog.0.9.md) — 0.9
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10
- [`archived_changelog.0.10.md`](../archive/v0.10/archived_changelog.0.10.md) — 0.10