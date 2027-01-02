# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——当前在办缺陷与已修复记录；不记设计决策（看 `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 534`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-533，递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有一部分落地，余下仍开放）、`已修复`（当前版本）、`归档`（`docs/archive/` 下的历史台账）。`已修复` 表按修复先后追加到表尾，不重排、不插行。

---

## 待处理

按**风险**分档；`plan.md` 按**时机**分档（P1–P4）。新问题先取 `rf-next` 编号再入档。

待处理 6 项（H1 0 项；H2 4 项待处理、4 项进行中）。

### H1 — 高风险：不做的风险高（尽快执行）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-522 | BoltDB 整书级缺陷：跨节单元/常量/路径计数不一致、模板句与源码分支/清理语义相反、封面/前置页与依赖方向缺失、图引用/重复表/索引章号错位 | 最新自动门禁 12/12、`book_score=100`；2+1 盲评 81.1/76.8/77.9（中位 77.9）未达 ≥80；继续按 `plan-156`→`plan-157`→`plan-158`→`plan-159` 收敛离线缺陷后再重跑 | `docs/plan/whole-book-remediation/plan.md`、`docs/plan/chapter-model/plan.md` | 进行中 |
| rf-527 | 盲评可读性/样板扣分：`问题/选择/不变量/失效后果`长句连排、`只读观测 N 个`/`公开入口行为 N 个`堆叠、跨章逐字重复模板段 | 把设计取舍与行为段改为自然句式并按章节去重；保留事实定位但仍由同一事实模型生成，补可读性/重复模板回归 | `data/tmp/plan159-paid/review/`、2+1 盲评报告、`src/python/ingest/design_choice.py`、`src/python/ingest/design_behavior.py` | 待处理 |
| rf-528 | 机制事实表中的调用实参与条件字面量被截空（`fs.StringVar(&cmd.DstPath, , , )`、`cmd.DstPath ==`、`options.CPUProfile !=`） | 在清理/抽象表达式时保留字面量与操作数，修断句；对典型调用/条件补黄金回归 | `data/tmp/plan159-paid/review/ch-6-cmd-bolt.packet.md`、盲评评审报告、`src/python/ingest/mechanism_body.py`、`src/python/ingest/mechanism_facts.py` | 待处理 |
| rf-529 | 第6章标题/骨架/图示主线错位：章题 `PageCommand`、主机制取 `CompactCommand.Run`、主单元写 `BenchCommand`，图 6-3 被跨类型引用；外部依赖把 `github.com/boltdb/bolt` 与内部边双算 | 由 `ChapterModel` 统一章题/主单元/主机制选择并校验一致；依赖分类按解析结果去重，图/表同源；补第6章回归 | `data/tmp/plan159-paid/review/ch-6-cmd-bolt.packet.md`、盲评评审报告、`src/python/ingest/narrative_plan.py`、`src/python/ingest/chapter_model.py` | 待处理 |
| rf-530 | 图示/表格呈现缺陷：第5章系统地图漏核心文件 `page.go`，全书概览图与章内图高度重复，第6章核心机制事实表以 `<br>` 堆叠超长；部分图把函数 `Open` 列入核心类型 | 图示选文件/类型严格由 `ChapterModel` 派生并去重；限制单表单元格长度或拆表；核心类型仅取 type 类单元；补结构和重复检测回归 | `data/tmp/plan159-paid/review/`、盲评评审报告、`src/python/ingest/architecture.py`、`src/python/ingest/narrative_figures.py` | 待处理 |
| rf-531 | 基准 `--rebuild` 调用破坏性 `rebuild-book` 重置书级 `book.toml`/配置/模板/基线，使基准重建覆盖书级配置/模板/基线，候选与对照不可比 | 在 `book_benchmark` 重建前后快照并恢复书级配置/模板/基线，仅刷新生成状态；补回归确保基准不覆写书级声明 | `src/python/core/book_benchmark.py`、`src/python/core/rebuild_book.py` | 进行中 |
| rf-532 | 混合渲染/生成缺陷（管线必修）：图 3-1 跨文件路径数/示例坐标与入口计数口径不一致、图 3-3 条件分支未区分入口拦截与主干失败、图标题及「取舍上/提示…回顾」等正文句式模板化 | 图示计数与分组严格由 `ChapterModel` 派生并补回归；图标题/条件说明/取舍/误区/练习给 LLM 留可写槽，管线只注入事实与硬约束，不写死句式 | `data/tmp/plan160-m1-auto/iter-124/`、`data/tmp/plan160-rf532-smoke2/iter-55/defect_digest.md`、`data/tmp/plan160-rf532-smoke2/iter-235/ch-3-bolt-tx.chapter.md`、盲评缺陷、`src/python/ingest/chapter_author_render.py`、`src/python/ingest/narrative_figures.py`、`src/python/ingest/narrative_layers.py`、`src/python/ingest/narrative_plan.py`、`src/python/lib/_llm_prompts.py`、`src/python/ingest/chapter_author.py` | 进行中 |
| rf-533 | 无人值守章节循环无效：无上限盲跑 121+ 轮后单章盲评停在 73.7–75.8，产物在少数版本间重复（iter-113=iter-117、iter-120=iter-121），缺陷未按可修面分流而反复重试 | 缺陷先标 LLM 可修/管线必修；管线缺陷先改渲染器与契约，LLM 缺陷进提示/校验；循环加入 `--stall-patience` 连续无提升停机与 `defect_digest.json/md`，agent 按摘要分流修代码/提示后从最佳样稿续跑 | `data/tmp/plan160-m1-auto/status.json`、`iter-124/summary.json`、`src/python/ops/chapter_loop.py`、`src/python/ops/chapter_digest.py` | 进行中 |

### H3 — 持续监控：兼容残留

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 900 行 | 围栏定位/锚回与 SVG/ascii 两种装配形态耦合；可把写 asset 的两种形态拆出 |
| `src/python/ingest/chapter_body.py` 853 行 | 尾部小节/模块版图已拆至 `chapter_body_tail.py`/`chapter_map.py`；可继续拆表格式小节包装 |
| `src/python/audit/style.py` 609 行 | 句式规则与行扫描/围栏判定分散在 `lib/_mdutil`；可按规则族拆分 |
| `src/python/audit/review_packet.py` 725 行 | 单章评审包与通用门禁复核包共用；可将单章收集与渲染拆出 |
| `src/python/lib/_config.py` 920 行 | `Config` 本体与书目发现/策略加载（`lib/_config_load.py`）可继续分拆 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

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
