# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 382`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-381，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本目录（`0.9-dev` → `docs/archive/v0.9/`），发布时再把剩下的
整段快照一并迁出。不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。
`进行中` 有义务：状态栏各用一句说清**已落地的是什么**与**仍开的是什么**，两句缺一句就等于没标状态。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 0 项（H1–H3 三张表都空）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记贴预算、需要预留拆分方向的存量文件：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/manuscript/diagram_assets.py` 890 行 | 占比 80%，三类动作挤在一处：围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 78%，正文的九组小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。拆分方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/lib/_config.py` 998 行 | 占比 99%，**余量只有 14 行，不得整文件重排**：一次格式化就能越过上限。版本与最后改动日期在 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变）。拆分方向是「书目发现／配置加载」与「路径与策略」两段；三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入 |

## 已修复

| # | 问题 | 修复方向 | 证据 |
| --- | --- | --- | --- |
| `rf-378` | 格式 churn 的判据只认空白差异（`git diff -w` 前后同一路径即算），而一次格式化同时会把单引号改成双引号、把实参拆行——`-w` 仍报这处差异，于是这类 churn 既不被点名，也就照样带进了提交。工作区当时正躺着这样一批：8 个文件（2 个源文件 + 6 个用例）全部是 AST 等价的改写，`scripts/check-churn.sh` 一个都没报 | 判据改成按 AST 相等判（`lib/_churn.py` 的 `same_syntax()`，`ast.dump` 逐字比较），`.py` 在空白判据之外再问一句「两版是不是同一段代码」；判据从 `check_runner.py` 抽出成独立模块，该文件由 1000 行（正好等于 `style.json [limits] sources` 上限、再写一行就红）回到 979 行 | 已修复：`test_lib_churn.py` 钉住「引号归一化算 churn」「真实改动不算」「新文件不算」「Markdown 仍走空白判据」；抽出后立刻在工作区当场点名了那 8 个文件，按 `git checkout --` 复原，工作区回干净，`scripts/check-churn.sh` 退出 0 |
| `rf-379` | 同一道阈值的兜底值与其默认值分歧：`_config.THRESHOLDS.get(key, n)` 的第二个参数是同一事实的第二份声明，而「一本书什么都不声明时得到什么」只在 `lib/_defaults/` 一处。`chapters_min_cross_refs` 已分歧（默认 2、兜底 1）：声明键缺失时门禁会静默按更松的数判，报文里看不出用了哪个数；其余八处兜底（`index_*` 四项）与打包默认一致，但没有任何判据拦住它们下次不同步 | 兜底值与打包默认对齐（今日判定零变化），并在 `style_schema.py` 新增 `COPIES` 判据：源码里出现的 `THRESHOLDS.get("键", 数字)` 必须与 `lib/_defaults/` 的默认值一致，否则判红并同时点名两侧；打包默认没有的键是代码自己的量纲默认值，不在判据范围 | 已修复：`test_audit_style_schema.py` 三条用例（一致即过、分歧点名两侧、未声明键放过）；对齐前判据命中 `crossrefs.py`，对齐后 `style_schema.py` 退出 0 |

| `rf-380` | `folder.md` 自己声明的用例总数无人核对：写「共 244 个测试模块、9 个夹具/工具模块」，实测 294 与 8。`doc_drift` 比的是目录里的**文件集合**，不是那句把它们加总的句子，于是每加一个门禁/用例文件，这个数就 silently 落后一格（这次落后 50）。 | 新增 `audit/doc_registry.py` 的 `check_suite_counts()`（`TOTAL`，由 `doc_drift` 调用）：把 `folder.md` 的「共 N 个测试模块、M 个夹具/工具模块」与 `src/test/` 的实测数逐项比，不符即判红并同时点名两侧；没有这句总数时不算缺口。 | 已修复：`test_audit_doc_drift.py` 三条用例（相符即过、陈旧时两侧都点名、没有总数不判）；`folder.md` 已改为 294／8，`doc_drift.py` 退出 0 |
| `rf-381` | 文件夹地图只被比「管理文档」与「测试套件」，`src/python/` 的模块没人比：17 个模块（`audit/placeholders.py`、`lib/_mdfigures.py`、`manuscript/rewrite.py` 等）在 `folder.md` 里没有行，地图读起来却像全的——新模块落地时只补了自己的用例行，自己的行漏了也没人发现。 | 新增 `audit/doc_registry.py` 的 `check_module_map()`（`MODULE`，由 `doc_drift` 调用）：`src/python/` 下每个模块（`__init__.py` 除外）必须在 `folder.md` 里被点名，裸名（`` `wrap_lines.py` ``）与带目录（`` `manuscript/wrap_lines.py` ``）都算登记；未登记即判红并点名路径。 | 已修复：`test_audit_doc_drift.py` 两条用例（未登记即报、带目录前缀算登记）；17 行已补进 `folder.md` 各自的分节表，`doc_drift.py` 退出 0 |

本版本的已修复条目已归档：见 [`archived_review-findings.0.9.md`](../archive/v0.9/archived_review-findings.0.9.md)。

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
