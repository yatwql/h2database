# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——当前在办缺陷与已修复记录；不记设计决策（看 `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 523`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-522，递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有一部分落地，余下仍开放）、`已修复`（当前版本）、`归档`（`docs/archive/` 下的历史台账）。`已修复` 表按修复先后追加到表尾，不重排、不插行。

---

## 待处理

按**风险**分档；`plan.md` 按**时机**分档（P1–P4）。新问题先取 `rf-next` 编号再入档。

待处理 0 项（H1 0 项；另 H2 0 项进行中）。

### H1 — 高风险：不做的风险高（尽快执行）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-522 | BoltDB 整书盲评 62.1/67.4：跨节单元/常量/路径计数矛盾、模板句与源码分支/清理语义相反、封面占位符与前置页/依赖方向缺失、图引用/重复表/索引章号错位 | 按 `plan-154` A 单一事实源 → B 语义契约 → C 结构呈现 → D 整书门禁与 manifest 系统整改，离线全绿后重跑付费整书盲评 | `data/tmp/plan153-m3-review/`、`docs/plan/whole-book-remediation/plan.md` | 进行中 |

### H3 — 持续监控：兼容残留

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 893 行 | 围栏定位/锚回与 SVG/ascii 两种装配形态耦合；可把写 asset 的两种形态拆出 |
| `src/python/ingest/chapter_body.py` 826 行 | 尾部小节/模块版图已拆至 `chapter_body_tail.py`/`chapter_map.py`；可继续拆表格式小节包装 |
| `src/python/audit/style.py` 609 行 | 句式规则与行扫描/围栏判定分散在 `lib/_mdutil`；可按规则族拆分 |
| `src/python/audit/review_packet.py` 668 行 | 单章评审包与通用门禁复核包共用；可将单章收集与渲染拆出 |
| `src/python/lib/_config.py` 920 行 | `Config` 本体与书目发现/策略加载（`lib/_config_load.py`）可继续分拆 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-500 | `content-report` 日志统计混入历史执行 | 日志计数按最近一次 build/deliver 窗口过滤 | `src/python/audit/content_report.py`、`src/test/test_audit_content_report.py` | 已修复：只统计最新 build/deliver 窗口，新增回归；定向 61 项测试通过 |
| rf-501 | PDF 分卷把无正文页 `part-001` 记成缩放警告 | 无正文页分部跳过 WARNING，真异常仍告警 | `src/python/render/pdf_split.py`、`src/test/test_render_part_scale_coverage.py` | 已修复：`part_scales` 只对含正文页的无读分部告警，回归已更新 |
| rf-503 | H2 重建稿坐标/符号、长句与薄节分布需复核基线 | 把逐章薄节数与长句比一并写入可读性棘轮基线 | `src/python/audit/prose_quality.py`、`src/test/test_audit_prose_quality.py`、`books/h2-source-code-analysis/baselines/prose_chapters.json` | 已修复：H2 基线已记录 13 章薄节/长句比，`--ratchet` 通过；高密度章重复句复核无堆叠 |
| rf-502 | H2 最新成对快照滞后于本次重建 | 复核当前手稿与产物后补建成对快照作新基线 | `data/snapshots/h2-source-code-analysis/2026-12-29*/manifest.json` | 已修复：已建立 2026-12-29 成对快照（手稿 20 文件、产物 5 文件，同批） |
| rf-504 | H2 重建后书稿门禁暴露历史/生成残留：5 处围栏 id 前缀失效、26 处不变量坐标未落在含规则词的源码行、2 处章节路径总数与 outline 不一致、7 处截断句 | 以 `fence_ids --write` 重写 id，按源文件规则词行校正不变量坐标与路径总数，清理断裂导语与块引用尾行，重跑 `fence_ids`/`book_consistency` 并重建校验 | `books/h2-source-code-analysis/manuscript/`、`logs/check-p1-2026-12-28.log` | 已修复：`fence_ids --check` 与 `book_consistency` 通过，H2 产物重新生成并刷新成对快照 |
| rf-505 | 测试分类与说明失准：多个 legacy 测试声明 `layer:infra` 却直接测 lib/audit/ingest/render/app/core；两个 to_epub 用例无真实工具却标 `tier:slow`；`test_print_pdf`/`test_script_entrypoints` 快档隐式触发真实 Chromium/pandoc；多个测试文件说明与内容无关 | 修正 taxonomy 对 legacy 文件名的规则，按主测层重标 TAGS，将纯桩用例移回快档，消除快档对真实工具的依赖，并把测试说明与 `folder.md` 对齐 | `src/test/_tags.py`、`src/test/test_meta_taxonomy.py`、`src/test/test_print_pdf.py`、`src/test/test_script_entrypoints.py`、`docs/managements/folder.md` | 已修复：137 项 taxonomy/check-runner 测试及 156 项相关测试通过，ruff 通过 |
| rf-506 | 删除 H2 `[sources].version` 后 `source_version()` 以书目录为基准解析 `pom_root`/`src_main`，找不到 `pom.xml` 就沿父目录追溯到工具链仓库，误读 `git describe`；H2 书稿配置还残留旧显式版本与附录数字编号 | `_book_versions.source_version()` 改按 `tree_root` 解析源树与清单路径；补齐 H2 与新模板的缺省字段，删除旧版本覆盖和附录数字编号 | `src/python/lib/_book_versions.py`、`src/test/test_lib_config_edges.py`、`books/h2-source-code-analysis/meta/book.toml` | 已修复：H2 `source_version()` 读出 `2.6.269-SNAPSHOT`，96 项相关测试通过 |
| rf-507 | `analyze` 重建 API 索引围栏时用章号生成命名空间 `ch-{cn}`，多章同文件（ch1-2/ch6-1/ch9/ch10/ch11-12）产出错误围栏 id，重跑后 `fence_ids` 回退 | 改用 `ctx.chapter_key` 生成围栏命名空间，补回归测试 | `src/python/ingest/api_sections.py`、`src/test/test_ingest_chapters_sections.py` | 已修复：`ApiSectionTest` 10 项通过，生成 id 与 `fence_ids` 期望一致 |
| rf-508 | Java 注释型不变量坐标指向注释块首行（`/*`/`/**`），`analyze` 重建后在 `book_consistency` 触发 fact-coordinate 失败 | 注释 invariant 行号改为块内第一条含 invariant 规则词的行，更新 Java 黄金夹具与回归 | `src/python/ingest/languages/java.py`、`src/python/ingest/languages/_java_lex.py`、`src/test/test_languages.py`、`src/test/fixtures/golden/java-edge-inventory.json` | 已修复：多行 Javadoc 回归通过，相关语言测试 211 项通过 |
| rf-509 | 合并章节文件（如 ch1-2/ch11-12）的 outline 路径总数与 generation evidence 子集口径不一致，重建后出现 path-count-mismatch（212/324 vs 575/595） | 新增 `outline.chapter_path_total` 并将完整章节路径总数传入 evidence/长文证据，保持去重与展示逻辑不变 | `src/python/ingest/outline.py`、`design_sections.py`、`chapter_body.py`、`longform_evidence.py`、`src/test/test_ingest_outline.py`、`src/test/test_ingest_chapters_sections.py` | 已修复：路径总数回归与 316 项相关测试通过，H2/BoltDB book_consistency 通过 |
| rf-510 | 生成器重复输出同一指针句及模板残句，`book_quality` 失败 | 风险/权衡要点分别指向不同事实表并改写模板句，机制表指引只保留一条带坐标句；补回归测试 | `src/python/ingest/design_bullets.py`、`design_fallbacks.py`、`reference_brief.py`、`src/test/test_ingest_longform_rationale.py`、`src/test/test_ingest_mechanism_facts_edges.py` | 已修复：`book_quality` exit=0、`book_proxy` passed=true、12/12 门禁与 `book_consistency` 通过 |
| rf-511 | 长句切分把标签前缀后的条件/承接从句在逗号处切成了独立句（`失效后果：若…之前。锁…`、`…数据页。留下…`、`…对应字段。diff …`） | 句切分识别标签后的条件起句与承接动词短语，不在其前切分；补三类回归 | `src/python/lib/_prose_format.py`、`src/test/test_lib_prose_format.py` | 已修复：`test_lib_prose_format` 20 项通过 |
| rf-512 | §3.5.1 写「公开入口行为 18 个」但未说明被跳过的核心入口 `Tx.Commit`，与全章 `Tx` 19 个公开入口口径不一致 | `entry_behavior_paragraph` 引导句显式注明核心入口与总数；补回归 | `src/python/ingest/design_behavior.py`、`src/test/test_ingest_chapters_figures_surface.py` | 已修复：公开入口计数回归与 65 项相关测试通过 |
| rf-513 | 设计取舍摘要把失败入口坐标误标为「失效后果」（§3.4.2 将 assert/panic 坐标写成失效后果），与正文语义撞名 | 将该摘要的失败条目改标「失败入口」，补回归 | `src/python/ingest/design_bullets.py`、`src/test/test_ingest_chapters_figures_surface.py` | 已修复：标签回归与相关 30 项测试通过 |
| rf-514 | 图 3-1 引导句固定写「箭头标注包依赖方向」，与单包多文件图中文件间协作/调用路径箭头语义不符 | 打包、树级与两书模板统一改为「包间依赖或文件间协作方向」，模板版本 10→11 并同步两书 book.toml；更新模板回归 | `data/templates/templates.toml`、`src/python/lib/_defaults/templates.toml`、`src/python/lib/_defaults/template-version.json`、两书 `meta/templates/templates.toml` 与 `meta/book.toml` | 已修复：模板契约 79 项相关测试通过 |
| rf-515 | 不变量/失败入口计数在流程约束、取舍摘要、章节小结重复披露（同一章多次「不变量 2 条、失败入口 3 条」类样板句） | 保留 synthesis 一处集中披露，流程/取舍/小结只保留指向与坐标，不再复述计数；更新回归断言 | `src/python/ingest/design_fallbacks.py`、`src/python/ingest/chapter_body_tail.py`、`src/test/test_ingest_longform_sections.py` | 已修复：相关 148 项测试通过 |
| rf-516 | 核心入口步骤链/失败分支交叉引用指向 §x.3.1 机制综述，而实际步骤表在 §x.5.2 核心机制事实，导致正文自指矛盾 | 将 reference_brief 与应用入口 note 的指针统一改为 deep_dive 事实表 §x.5.2；补/改回归 | `src/python/ingest/reference_brief.py`、`src/python/ingest/design_fallbacks.py`、`src/test/test_ingest_design_delegation.py` | 已修复：相关 94 项测试通过 |
| rf-517 | 机制调用分析只在顶层扫描控制语句，循环体内部的 `if` 分支被漏记（如 `Tx.check` 的两个条件分支记为 0） | 允许循环体内的控制语句进入分支扫描，仍不把嵌套在普通条件块内的控制提升为顶层分支；补回归 | `src/python/ingest/mechanism_call_plan.py`、`src/test/test_ingest_mechanism_facts_edges.py` | 已修复：嵌套循环分支回归与相关 146 项测试通过 |
| rf-518 | 单包类型表引导句写「`{top}` 的前 N 个类型」，与单包多文件章节按所选单元列类型的口径不符 | 打包与默认模板的 `types_intro_single` 改为按本章选入类型数列出，模板版本升至 12 并同步两书 `book.toml`；更新模板回归 | `data/templates/templates.toml`、`src/python/lib/_defaults/templates.toml`、`src/python/lib/_defaults/template-version.json`、`src/test/test_core_scaffold_branches.py`、`src/test/test_core_template_sync.py`、`books/boltdb-source-code-analysis/meta/templates/templates.toml`、两书 `meta/book.toml` | 已修复：模板版本 12 与两书同步，模板及脚手架回归通过 |
| rf-476 | BoltDB 第 3 章图示、事实表、跨节复述与入口叙事缺陷（单章验收线 ≥80） | 单包多文件系统地图按文件清单绘制；重复指针与模板残句收敛；长句切分、入口计数与交叉引用、循环条件分支、单包类型表口径修正 | `books/boltdb-source-code-analysis/manuscript/ch-3-bolt-tx.md`、`books/boltdb-source-code-analysis/baselines/stability.json` | 已修复：单章受控运行 20 调用/0.734857 元/12 门禁，三评 77.9/88.4/86.3，均值 84.2、中位 86.3；各维 ≥3、无维度 <2；候选已落盘并刷新稳定性基线 |
| rf-519 | 长句切分后的事实从句脱离条件/入口/坐标：跨节重复批量赋值模式句、跨机制重复分支返回与落点碎片、跨入口重复签名，BoltDB 第 3 章 `repeated_fact_sentences` 4 处 | 条件分支效果并入带坐标的条件句；落点条目收进所属机制句；公开入口行为段的批量赋值只留结论与坐标，模式只在核心机制事实展开；重复签名补坐标；补回归 | `src/python/ingest/design_behavior.py`、`src/python/ingest/design_fallbacks.py`、`src/test/test_ingest_fact_sentence_dedupe.py`、`src/test/test_ingest_design_delegation.py` | 已修复：第 3 章 `repeated_fact_sentences` 归零，`book_quality`/`book_consistency` 与 11 项基准门禁通过，相关 336 项测试通过 |
| rf-520 | 隔离嵌套树下 `book_choice.cleanup_stale()` 误删外层仓库的 `book-*-content.yml` workflow，破坏陌生库/脚手架隔离验证 | workflow 清理仅处理当前树容器内的遗留，不向上误删外层工作流；补两条回归测试 | `src/python/core/book_choice.py`、`src/test/test_core_scaffold_branches.py`、`data/tmp/plan153-m4/README.md` | 已修复：脚手架/启动契约 136 项与 56 子测试通过，M4 隔离 Caddy 双跑一致 |
| rf-521 | `longform_rounds` 门禁在全拒收/零审稿时仍判 ok=true，报告 calls 少计契约修复调用，`llm_metrics` 将拒收行错归类；`BOOK_LLM_OFFLINE=1` 无拦截且默认 longform 路径无界 | 收紧门禁判据与 ledger 计数归类、加离线拦截与有界默认，补回归 | `src/python/lib/_benchmetrics.py`、`src/python/core/book_benchmark.py`、`src/python/lib/_llm_contract.py`、`src/python/lib/_llm.py`、`src/python/core/longform_rounds.py`、`src/test/test_core_book_benchmark.py`、`src/test/test_lib_llm_contract.py`、`src/test/test_core_longform_rounds.py`、`src/test/test_llm_offline.py`、`data/tmp/plan153-longform-fix/README.md` | 已修复：门禁要求 errors=0、calls>0、accepted_drafts>0 且 review_calls>0；契约修复调用计入报告与 counts；ledger 条目带 kind 且 `llm_metrics` 兼容旧行按 task 归类；`BOOK_LLM_OFFLINE=1` 在网络 provider 前拦截；默认 CLI 应用有界章节/任务上限；定向 223 项测试与架构检查通过 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
- [`archived_review-findings.0.7.md`](../archive/v0.7/archived_review-findings.0.7.md) — 0.7
- [`archived_review-findings.0.8.md`](../archive/v0.8/archived_review-findings.0.8.md) — 0.8
- [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md) — 0.9
- [`archived_review-findings.0.10.md`](../archive/v0.10/archived_review-findings.0.10.md) — 0.10
