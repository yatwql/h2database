# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 481`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-480，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有
一部分落地，余下仍开放）、`已修复`（当前版本，已修复的行可随时迁入当前版本目录）、`归档`（`docs/archive/`
下的历史台账）。已修复的行**随时**可迁入当前版本的归档目录，发布时再把剩下的
整段快照一并迁出。`已修复` 表按修复先后**追加到表尾**，不重排、不在表中间插行——行序就是修复时间的记录，归档按原序搬移。
不写「已解决」「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档。

待处理 0 项（H1 0 项、H2 0 项）。「登记」一表只留拆分方向，不阻塞。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-476 | recheck48 三评 71.6/68.4/60.0（均值 66.7）未达 ≥80：Commit 走查在 §3.1/§3.3.1/§3.5.1 重复；`!=` 断句破损（`= nil 时从 tx.pages 取页` 残句）；图 3-1 单包单框、图 3-2 缺 freelist/meta 边；模板槽位重复率高、只读调用链套「标出每一跳改变状态」失配模板；`pages` 字段误标（第5章）；计数值与表头重复 | 生成器/模板/风格模板/基线模板层整改：跨节重复句在生成器侧去重（不靠提示词）；断句边界以运算符与标点为界修正；图示生成补 freelist/meta 协作边并把单包分层图升级为事务层协作者图；计数披露单一来源；表头重复与类型名内括注由模板修；只读链模板按调用链形态适配；补回归与负向门禁 | `data/tmp/plan148-recheck48/reviews/reviewer-{1,2,3}.md`、`review-packet.md` | 进行中 |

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
| `src/python/manuscript/diagram_assets.py` 893 行 | 占比 89%，围栏定位与锚回（`owned_fence`/`gaps`/`normalise`）、SVG 与 ascii 两种写法的装配（`write_asset`/`render_*`）、CLI 与批处理编排挤在一处。拆分方向：把「动作分发与批处理」留在原文件，把「写 asset 的两种形态」拆出去；`DRAWN_ELEMENTS` 的空图判据与两种形态一起走 |
| `src/python/ingest/chapter_body.py` 826 行 | 占比 83%（已拆出 `chapter_body_tail.py` 与 `chapter_map.py`），正文的其余小节、习题与术语块、`render_chapter` 都在这里；驱动那半（生成哪些章、何时重写、报告什么）留在 `ingest/chapters.py`。剩余拆分方向是「表格式小节」的 `_api_sections`/`_reading_sections` 薄包装与「散文式小节（导读、小结、视角）」；`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 61%，已低于 65% 的登记线；句式规则按规则族拆开（单调／重复／段落各自成函数），行扫描与围栏判定在 `lib/_mdutil`（`fence_mask()`）。剩余方向是句切分 |
| `src/python/audit/review_packet.py` 668 行 | 占比 67%，单章评审包输入快照（术语表、被引用章节、书级地图、源码坐标与清单）与通用门禁复核包共用一份文件。拆分方向：把单章评审包的收集与渲染拆到独立模块，文件内只留通用门禁复核包与 CLI 入口 |
| `src/python/lib/_config.py` 920 行 | 占比 91%；书目发现与策略加载已拆到 `lib/_config_load.py`，余下为 `Config` 本体、活动书门面与转发 |

## 已修复

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-478 | CI 在第二本书入库后全红：三个 workflow 解析活动书时无 `.active`、两本书歧义即拒绝（`books 里有 2 本书…用 --book 指定`），自 boltdb 书入库起所有推送均红 | workflow 显式钉 `BOOK_ROOT`：工具链 CI 钉参照书 h2，两本书各自的内容 workflow 钉各自书 | `.github/workflows/{bookwright,book-h2-source-code-analysis-content,book-boltdb-source-code-analysis-content}.yml` | 已修复（本地同口径演练通过，CI 复跑验证） |
| rf-479 | `chapter_body.py` 944 行逼近预算（占比 94%），模块版图与核心类型两个表格式附录（`_map_sections` 133 行）与散文小节挤在一处 | 拆出 `ingest/chapter_map.py`（`map_sections` + `_map_intro`/`_package_table`/`_type_blocks`/`_empty_sections`，依赖经 `mod` 传入与 `chapter_body_tail` 同模式），`chapter_body._map_sections` 改为薄委派；`chapter_body.py` 944→826 行，无超长函数新增；同步文件夹地图与登记行 | `src/python/ingest/chapter_map.py`、`src/python/ingest/chapter_body.py`、`src/test/test_ingest_chapters_sections.py` 等 109 项 | 已修复（拆分回归通过） |
| rf-480 | `audit/script_contract.py` 的 `library` 免检清单硬编码 60 余条模块路径，每拆一个新库模块都要改审计表，属维护债务 | 改为形状规则：只定义名字（函数/类/常量）或只做导入的模块即库模块免检，无任何绑定且不执行才判「无入口」；免检清单整段删除；补回归 | `src/python/audit/script_contract.py`、`src/test/test_audit_script_contract.py`（16 项） | 已修复（脚本契约全树通过） |
| rf-477 | pre-push mixed 档在同日已有 `logs/check-mixed-<日期>.log` 时重写该文件，被 `_fsutil` 仓库写守卫判红（首次创建放行、重写判红），推送被拒；删当日日志后重推即过 | conftest 的豁免正则未接受 `tree/` 前缀（树快照路径带前缀），把当日自己的 `check-<mode>-<date>.{log,jsonl}` 误当泄漏；抽取 `_isolation.strip_runner_reports` 并接受前缀，补回归 | `src/test/_isolation.py`、`src/test/conftest.py`、`src/test/test_isolation.py` | 已修复（同档重跑不再误判） |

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
