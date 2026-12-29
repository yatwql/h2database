# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **plan-154 立项**：针对整书盲评 62.1/67.4，登记单一事实源、语义契约、结构呈现、整书门禁四批整改计划并同步相关任务前置与验收。
- **plan-153 M5 固定语料矩阵扩充**：固定清单统一收入多语言确定性夹具（`generate: deterministic`）与只读书/真实树（`generate: none`），manifest 条目可声明 `generate` 覆盖默认模式且书条目只允许 `none`；14 条目两次 `book_eval` 均一致且 `outcome=ok`，避免分清单人工拼接并保持 `books/` 零写入。
- **plan-153 M3/M4 进展**：整书离线确定性回放达 12/12 门禁与质量零问题；调用图路径采样/长句分组修复，Caddy `longform_rounds` 可运行并登记 rf-521。
- **plan-100 收口**：Java 文档块/失败抽取沉淀为可配置共享底座，六语言适配器与真实树/黄金锁验证通过。
- **plan-92 通用文档块与事实语义契约**：共享底座统一 failures/invariants 行 schema、mode/kind 词表与截断规则，文档摘要提取形状下沉为可配置 `DocSummarySpec`；六个语言适配器只保留本语言语法规则，补 `doc-present`/`doc-missing` 黄金夹具、共享底座单测与多语言事实契约矩阵断言。
- **测试隔离强约束**：`conftest` 会话快照覆盖整个 `books/` 树，禁止测试/脚手架/回放在 `books/` 创建临时书；硬性规则与 `testplan.md` 同步。
- **plan-135/152 摘录上限与去重修复**：源码摘录遵守 16 行上限并按符号身份去重，离线整书 `narrative_ratio` 0.431→0.474、最低章 0.368→0.418；plan-153 M5 多语言确定性核对 6/6 一致。
- **plan-148 / plan-149 收口**：第3章三评 84.2/86.3 验收达标，单章成本同口径证明 ≤整书 1/4，评估报告补齐预算/回滚字段。
- **plan-101 / rf-520 收口**：启动器与渠道兼容完成 M4 脚手架/启动复验，修复隔离树误删外层 workflow。
- **plan-149 单章成本同口径证明**：`audit/cost_audit.py` 兼容无 `kind` 的整书 usage 账目并新增 `--report`/`--budget`/`--out` 证据复算；BoltDB 第3章 recheck83 单章 0.734857 元（20 次、33,367 token、1 元/40 次预算内、零拒收零拒绝、12/12 门禁）对整书 3.529318 元/50.219997 元账目比值 0.2082/0.0146，均 ≤1/4，同 provider/model/CNY 且零未定价。

- **rf-519 事实句坐标绑定与去重**：条件分支效果、落点条目、批量赋值与重复公开签名携带条件/机制/坐标，消除跨节与同节重复事实句；BoltDB 第3章 `repeated_fact_sentences` 归零。
- **rf-518 单包类型表模板口径对齐**：`types_intro_single` 改为按本章选入类型数列出，模板版本升至 12 并同步两书。
- **rf-476 单章验收达标**：BoltDB 第3章 recheck83 受控重建三评 77.9/88.4/86.3，均值 84.2、中位 86.3，12/12 门禁与零拒收；候选与稳定性基线已落盘。
- **rf-517 循环内条件分支识别**：机制调用分析扫描循环体内部的 if 分支，`Tx.check` 等入口不再漏记条件分支。
- **rf-516 交叉引用修复**：核心入口步骤链/失败分支指针统一指向核心机制事实表 §x.5.2。
- **rf-515 重复计数样板句收敛**：不变量/失败入口计数只在 synthesis 披露一次，流程、取舍与小结改为 pointer。
- **rf-514 图 3-1 引导语义对齐**：模板引导句改为包间依赖或文件间协作方向，模板版本升至 11 并同步两书。
- **rf-513 失败条目语义修复**：设计取舍摘要中的失败坐标改标「失败入口」。
- **rf-512 入口计数口径修复**：公开入口行为段显式标注核心入口与总数，消除 §3.5.1 与 §3.8.3 的 18/19/20 计数矛盾。
- **rf-511 句切分修复**：保留标签前缀后的条件从句与承接从句，不再把长句在逗号处切成残片。
- **M1 统一离线评估入口**：新增 `core/book_eval.py`，按固定语料 manifest 两次确定性运行并比对 metrics/gates，校验语言黄金夹具与 LLM 用量零变化，报告落盘 `data/tmp/eval/`；固定语料 BoltDB + Caddy 两次一致（`outcome=ok`），source 条目使用隔离容器树，语言黄金夹具与 LLM 用量零变化校验通过。
- **rf-476 可读性单根因（rf-510）**：消除跨节重复指针句与模板残句，replay3 离线回测通过 book_quality/book_proxy 与 12/12 门禁。
- **生成器确定性回归修复**：Java 注释不变量坐标锚到规则词行；合并章节文件路径总数统一按 outline 章节口径；
- **rf-476 离线单根因（图 3-1）**：单包多文件系统地图按文件清单绘制文件块、跨文件协作箭头与省略文件计数，不再误用单文件类型卡分支。
- **生成器围栏命名空间修复**：`api_sections` 生成的索引围栏 id 改用文件 `chapter_key`，多章同文件重跑不再产生失效 id。
- **H2 配置清理**：删除遗留的 `[sources].version` 显式覆盖与附录数字编号，补齐模板中的展示标题、运行页眉、长文审稿和 LLM 任务契约；`_book_versions` 改为按树根解析 `pom_root`/`src_main`，从 `pom.xml` 读取 `2.6.269-SNAPSHOT`。
- **测试套件梳理**：重分 legacy 测试的 layer 标签、把不依赖真实工具的 to_epub 用例移回快档，移除 fast 套件对真实 Chromium/pandoc 的隐式依赖，并修正测试文件说明与 `folder.md` 描述。
- **配置同步与模板对齐**：H2/BoltDB 模板版本升至 10；补齐两书 `style.json` 缺失默认键，树级 `data/config/style.json` 与 H2 本地配置对齐，`data/templates/templates.toml` 对齐打包默认文案。
- **H2 重建与快照**：H2 重新生成并校验全部产物（MD/HTML/EPUB/PDF/印刷 PDF），刷新 2026-12-28 成对快照与逐章薄节/长句比基线；BoltDB 同步模板缺失配置。
- **rf-500/501/503 修复**：`content-report` 只统计最新 build/deliver 日志窗口；PDF 分卷对无正文页分部不再告警；`prose_quality` 增加逐章薄节棘轮基线。
- **立项通用多语言多书流水线（plan-153）**：以可复现评估底座、固定语料矩阵和“离线先行→单类根因→预算闸门”为总目标，同步调整存量计划项的前置/验收与 `rf-476` 的基线/复评口径（BoltDB 第 3 章基线 76.5）。
- **台账与迭代计划状态清理**：`plan.md`、`review-findings.md` 与 `docs/plan/` 删除旧轮次评分、历史复盘与已归档流程痕迹，只保留当前状态、剩余任务与最新验收口径；`folder.md` 补登 `general-pipeline/plan.md`。
- **CI 修复**：更新 `plan-148` 验收契约测试以匹配清理后的“当前基线”口径，并重建第 3 章后刷新稳定性基线（`stability.json`）。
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
