# 通用成书流水线与默认模板包（plan-111）

> **状态：已完成**——已落地语言无关 Source Model 与可选 Git 变更活跃度信号、基于重要性的章节规划与正文证据接入、统一默认包契约（`book.toml` 模板与完整基线种子）、生成侧修复（单元章事实过滤、测试文件行过滤、跨章引用解析与密度、章节小节顺序编号）、公开包/单元/API 覆盖矩阵（章节映射与正文证据）、多轮审稿流水线（三视角、逐字引用过滤、去重与确定性报告）以及通用书籍评分工具 `audit/book_score.py`（含合成高/低分与小/大仓库形态回归）；真实三仓评分基线已记录（boltdb 92.5、bookwright src/python 87.1、h2 Java 主源码树 73.6）。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**通用成书流水线与默认模板包的设计与判据**——Source Model、活跃度、覆盖矩阵、审稿与书籍评分。

## 现状
已完成：`ingest/source_model.py` 从源码清单构建包/单元节点、调用与依赖边、失败/不变量计数与测试单元分类，并用规模、公开 API、调用度、依赖扇入与文档覆盖计算确定性重要性分数；`ingest/digest.py` 在分析根是 Git 工作树时用有界 `git log --relative --name-only` 收集最近提交次数与最后变更日期，按最长包路径前缀映射到包（兼容根路径与多语言前缀键），命令缺失/非仓库/失败时静默省略，并在包节点上暴露 `activity`（`commits`/`last_change`）；源模型以有界提交量（`0.3*log2(min(commits,200)+1)`）加相对最新变更的衰减项给包与单元加分，缺失活跃度为 0，同输入评分确定；`chapter_plan`/`outline`/`chapter_body` 改为经 Source Model 选择实质单元、过滤测试单元并生成标题/简介与证据坐标；`outline` 按单元拆章时按所选单元文件过滤失败/不变量/调用路径，并排除测试文件与 `tests/` 目录行；`chapter_body` 用全书章节表解析跨章引用标题（末章回指上一章、单章书省略链接），每章满足 `chapters_min_cross_refs`，小节编号不重复不跳号；`lib/_defaults/` 收拢为统一默认包（`book.toml.tmpl`、覆盖 `baselines.py --check` 所需基线的 `baselines/manifest.json`、与 schema 一致的配置/风格/模板/语言包），脚手架只从默认包生成且写出的空基线种子可通过 `baselines.py --check`；Go 适配器按声明体实际跨度计量单元行数并忽略 `DO NOT EDIT`/`Copied from` 样板注释。活动 boltdb 书已按当前默认包重刷模板与配置、补齐基线种子，并用刷新后的源码清单重跑确定性章节规划、大纲与 5 章正文。覆盖矩阵 `audit/source_coverage.py` 从源码清单、章节映射/outline 与手稿构建公开包/实质单元/关键 API 的确定性矩阵，分别报告章节映射与正文证据（选择器/名称/API/坐标），支持 `--json`/`--report-only` 并在无源码清单时优雅跳过；多轮审稿 `core/review_rounds.py` 以 `review_technical`/`review_structure`/`review` 三视角按章与各轮调用模型，逐字引用过滤后按 `(file/chapter/section/quote/reason)` 跨视角与各轮去重，把确定性报告写到 `state/review-report.json`，语言包同时收 `review_technical`/`review_structure` 提示词且不写手稿或基线。评分工具 `audit/book_score.py` 汇总覆盖矩阵完整度（40）、跨章引用解析与密度（20）、空壳图（15）、测试污染（15）与章节深度（10）为确定性 0–100 分，输出 JSON/文本，无清单/无手稿时优雅降级；`test_audit_book_score.py` 覆盖合成高分/低分、确定性、无清单/无手稿与小/大仓库形态排序回归。活动 boltdb 书当前读数 93.5 / 100（覆盖 33.5/40：166 项中 139 项完整、27 个 API 缺正文证据；跨章引用 20/20；空壳图 15/15；测试污染 15/15；章节深度 10/10，均行 227.2 对目标 150）。

## 动作
已做：建立语言无关 Source Model 与重要性排序；接入 Git 变更活跃度信号与有界评分；接入章节规划/大纲/正文精读；把 `lib/_defaults/` 整理为统一默认包并让脚手架从默认包生成（含完整基线种子与一致性测试）；修正单元拆章事实归属、测试行过滤、跨章引用与章节编号，并重生成活动 boltdb 书；接入覆盖矩阵（公开包/单元/API 的章节映射与正文证据）与多轮审稿（技术正确性、架构连贯性、读者理解三视角、逐字引用过滤与跨视角/各轮去重、确定性报告）；新增 `audit/book_score.py` 评分工具、合成小/大仓库形态回归测试并记录 boltdb 当前读数。

真实三仓评分基线：用 `audit/book_score.py` 在 boltdb（小，92.5/100）、bookwright `src/python`（中，87.1/100）、h2 Java 主源码树（大，73.6/100）上跑通并记录，合成小/大形态回归与三仓基线作为后续评分回归基准。

## 验收
换任意语言/陌生仓库只改 `book.toml [sources]` 与配置即可运行，工具链代码无书籍/仓库专名；公开包/入口/核心类型有覆盖矩阵与证据引用，生成书无占位行/模板重复/测试单元混入；新书配置/风格/模板/基线模板齐全且 `config_schema`/`style_schema`/`doc_drift`/`plan_coverage` 通过；boltdb 与小/中/大三仓库回归评分较当前提升且不出现对特定仓库的特判。

已满足：Source Model 与重要性排序、Git 变更活跃度信号与有界评分、测试单元与测试文件行过滤、章节标题/简介取实质单元、单包正文无重复比较/占位/`unknown` 泄漏、单元拆章每章带相关失败/不变量/路径事实、跨章引用标题来自全书章节表且无悬空引用、章节小节编号不重复不跳号、默认包完整基线种子让新书通过 `baselines.py --check`、Go 声明跨度计量与样板注释过滤、公开包/实质单元/关键 API 覆盖矩阵（章节映射与正文证据，无清单优雅跳过）、多轮审稿流水线（三视角、逐字引用过滤、去重、确定性报告）与通用书籍评分工具（合成高/低分及小/大仓库形态回归、确定性、无清单/无手稿降级）；活动 boltdb 书已按当前默认包重刷模板与配置、补齐基线种子并重新生成 5 章正文（无测试单元选择器/路径、`org/example`/`unknown` 模板泄漏；跨章引用与基线检查通过），当前 `book_score` 读数 93.5/100；`plan_coverage`、工具链架构门禁与当前活动书配置下的 `config_schema`/`style_schema`/`doc_drift` 均绿。

真实三仓基线已记录并作为后续回归基准（boltdb 92.5、bookwright src/python 87.1、h2 Java 主源码树 73.6），plan-111 验收项全部满足。

## 事实位
`docs/plan/generic-book-pipeline/`。
