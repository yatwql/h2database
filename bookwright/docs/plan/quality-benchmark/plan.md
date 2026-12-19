# 陌生仓库成书质量基准与迭代打磨（plan-118）

> **状态：进行中**——基准协议、自动报告工具、语料放置口径、人工评分表与确定性基线已落地；多语言适配器与生成缺陷按基准读数修复并带回归测试；双盲人工评分与 LLM 复跑稳定性、超大仓复核等缺口仍开放。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**陌生仓库成书质量基准与迭代打磨的协议、读数与缺口**——语料、自动报告、评分表与当前读数。

## 现状

工具链已有确定性的 `audit/book_score.py`（0–100 评分）与 `audit/source_coverage.py` 覆盖矩阵、`core/longform_rounds.py` 长文审稿修复编排，以及 CLI/TUI/Web 三渠道的 LLM 生成入口。通用基准工具 `core/book_benchmark.py` 对给定书根或源码树执行可选准备（脚手架/重建/模板同步/确定性或 LLM `analyze`），串联现有门禁与阈值读数，采集手稿结构/篇幅/图表计数、覆盖矩阵、评分分项、LLM 用量/token/费用、长文审稿报告与耗时，把结构化 JSON 写到 `data/tmp/benchmarks/<slug>-<timestamp>.json` 并打印摘要；退出码 0 全门禁通过、1 报告已写但有失败项/无手稿、2 用法或环境错误。确定性模式显式 `--no-llm`（`_chapter_args` 传递、`ingest/chapters.py` 支持、基准工具保留临时关闭配置键的防线），避免配置默认值把确定性基线变成模型调用。

人工评分维度、0–5 分锚点、权重、通过阈值、双盲流程与实验模板见 `docs/managements/benchmark-rubric.md`；语料快照只允许放在 `data/tmp/bench-corpora/<语言>/<仓库>-<提交>/`（已忽略），另有本地只读真实树 `data/tmp/c`、`data/tmp/python`、`data/tmp/rust`、`data/tmp/skywalking`；均不入库、不把仓库名或章节名写进工具链。

## 基准协议

固定顺序：脚手架/重建 → 模板同步 → 确定性 `analyze` 或 LLM `analyze-llm`（1-1）/ `replan-chapters`（1-3）→ 长文审稿 → 现有门禁与 `book_score` / `source_coverage --json` → 读 `state/longform-report.json` → 结构化报告；确定性模式至少两次独立构建且 `metrics` 逐项一致；LLM 模式在预算内跑两次并记录模型、调用次数、token、费用与耗时。

## 当前语料与读数

| 语料 | 来源口径 | 当前读数 |
| --- | --- | --- |
| boltdb | 受控基准书（snapshot + `--scaffold`） | 确定性：6 章/2,792 非空行/门禁 11/11/覆盖 100%/`book_score` 100；LLM：6 章/2,921–2,926 非空行/157 节/21 图/50 表/1,421–1,409 坐标/覆盖 100%/机制 279/279/`book_score` 100/判定门禁 11/11（`longform_rounds` 仍待复跑确认） |
| C | `data/tmp/c`（3 `.c`/0 `.h`，3,148 行） | 确定性：1,134 非空行/门禁 11/11/覆盖 100%/`book_score` 100；calls 留空（见 plan-91） |
| Rust | `data/tmp/rust`（toydb，49 `.rs`/15,501 行） | 确定性：3,516 非空行/22 图/51 表/1,089 坐标/覆盖 100%/`book_score` 100/门禁 10/10 以上 |
| Python retype | `data/tmp/python`（`src/` 139 `.py`/19,870 行） | 确定性：修剪产物后 20 包/139 文件/20,009 行、覆盖 100%、`book_score` 96.2（`src` 包摘要提及 `src.test` 测试污染误报）、门禁 9/9、`source_refs` 561/561 |
| H2 脚手架 | `h2/src/main`（`--package-prefix org.h2`） | 确定性：33 章/23,606 非空行/102 图/288 表/门禁 11/11/覆盖 100%/`book_score` 100；平均句长 48.0 > 45（只报问题） |
| 中/大型多语言 | `bench-corpora/` 下 caddy/prometheus/gson/commons-lang/fastapi/django | 确定性基准覆盖 100%、`book_score` 100、门禁 9/9 以上；Django 等超时与性能问题已修 |
| SkyWalking | `data/tmp/skywalking`（2,608 `.java`/290,832 行） | 探测：64 章/35,400 非空行/覆盖 100%/`book_score` 100/49.79s；修复后完整复跑待做（plan-120） |
| 工具链自身 | `src/python`（258 `.py`/85,452 行） | 确定性：9 包/1,781 单元/1,862 API 覆盖 100%、1 章/4,334 非空行/3,776 坐标、`book_score` 92.0、门禁 9/10（`crossrefs` 单章失败，见 plan-121） |

H2 参考书 (`books/h2-source-code-analysis`) 仅作参照读数（无当前 `source-inventory.json` 时 `book_score` 记不可用），不作生成目标。参照剖面与分阶段路线见 `docs/plan/reference-method/plan.md`。

## 已修复的通用缺陷（现行为）

- **覆盖与公开面**：Go 适配器把 `api`/`api_lines`/`public_methods` 收窄为导出方法；`outline.py` 生成 `api_surface` 覆盖所有公开生产 API（排除测试）；`api_sections.py` 在确定性章节输出完整公开入口索引，覆盖矩阵与正文证据用同一公开边界；Java 接口隐式公开方法与 Python 函数自 API 纳入矩阵。
- **规模与依赖口径**：`lib/_sourceclass.py` 路径感知辅助包判定接入 source_model/chapter_plan/outline/source_coverage；`dependency_profiles` 区分项目内/标准库/第三方；`file_lines` 计真实文件行数、测试文件单列 `test_totals`；`Analyzer.analyze` 排除测试/辅助文件。
- **章节与标题**：`chapter_plan` 多包预算上限 64 并按包数/实质单元数缩放、主导包取标题/简介单元；确定性标题/简介改用角色主题、单元种类、调用枢纽与规模占比生成架构主题，保证标题与 slug 唯一。
- **叙述/表格/图示**：`chapter_body`/`design_sections`/`api_sections` 把重复证据表改为证据驱动的要点与段落，合并逐类小 stub，移除重复知识点表；叙述占比达标、表格大幅减少。
- **长文审稿**：`longform_evidence` 机制档案坐标/符号并入任务 `anchors`/`symbols`；`longform_apply` 只写入通过契约/引用复验的文本并在失败时回滚；`_llm_contract` 接受事实命名空间限定名与事实/摘录引用，收窄绝对断言误拒。
- **provider 与记账**：provider 会话头/model 默认路由可配置（`deepseek-main` 默认，`opencode-go` 用 headers 注入会话头）；`supports_thinking: false` 与 thinking-only 自动重试；错误包零费用 `billed:false` 记账；`_complete_anthropic` 透传 thinking 并把失败响应计入 `llm-usage.jsonl`。
- **语言适配器**：Go 分组声明与导出常量/变量、跨类型调用行、声明文档；Rust 顶层 `fn`/`const`/`static`/`type` 项、`#[cfg(test)]` 屏蔽、`use`/`pub use` 依赖、`mod.rs`/`lib.rs`/`#![doc]` 摘要；Kotlin/C/Python 顶层声明面与声明文档；共享 `_syntax.py` 词法扫描、句切分、字面量与注释跨度；C 声明跨度行数与非 `static` 顶层函数导出。
- **快照与工具**：`audit/placeholders.py` 基线为空且带 `--json` 时输出合法 JSON；`source_refs` 按路径后缀消歧重复基名并把 `ambiguous`/`missing`/`offset` 与符号漂移纳入 JSON 与退出码；`test_core_book_benchmark.py` 覆盖指标、退出码、缺失产物、无源码仓与语言探测。

## 跨仓库缺口

- 双盲人工评分与两次完整 LLM 复跑稳定性（plan-119）：三轮盲评均未达 80 门槛，最新缺陷转入 plan-125/126/127 并已修复，复评待执行。
- Python 真实树仍有 2 章（连通分量整包成章）、`src.test` 摘要测试污染误报（`book_score` 96.2）。
- C/Rust 调用边抽取（plan-91）、单文件内单元分章/空文件包/私有类型展示（plan-12/124）。
- SkyWalking 修复后完整复跑（plan-120）；工具链自身语料单章 `crossrefs`（plan-121）。
- H2 脚手架平均句长 48.0 > 45（只报问题，评审节点一并评估）。

## 动作

- 按 `docs/plan/reference-method/plan.md` 的阶段路线（S0–S3）推进：先量参照读数并校准评分量表，再推进机制优先的结构改造与快层断言。
- 逐项关闭跨仓库缺口并回填基准报告：调用边模型（plan-91）、SkyWalking（plan-120）、自书语料（plan-121）、适配器边界（plan-124）。
- 研发链路、提示词、模板、门禁改动后用同一快照与同一门禁集重跑确定性基准，两次一致且无退化再进入 LLM 复跑与盲评。

## 验收

评测协议与评分表可复跑，快照语料只落 `data/tmp/`；多语言中/大型仓各轮实验自动产出 `book_score`/覆盖/门禁/成本报告并可对比；boltdb 与 H2 对照实验有最新读数、失败项清单与工具链修复记录；重复实验质量读数稳定且回归测试绿。

## 事实位

`docs/plan/quality-benchmark/`；基准工具 `core/book_benchmark.py`、`core/longform_rounds.py`、`core/longform_apply.py`；读数 `audit/book_score.py`、`audit/source_coverage.py`、`audit/book_quality.py`；语料口径与评分表 `docs/managements/benchmark-rubric.md`、`docs/plan/quality-benchmark/plan.md`；基准报告 `data/tmp/benchmarks/`。
