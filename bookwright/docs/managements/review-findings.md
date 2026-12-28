# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**问题台账**——当前在办缺陷与已修复记录；不记设计决策（看 `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 500`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-499，递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有四个**：`待处理`（未开工；含 H1/H2/H3 分档与文件膨胀登记）、`进行中`（已有一部分落地，余下仍开放）、`已修复`（当前版本）、`归档`（`docs/archive/` 下的历史台账）。`已修复` 表按修复先后追加到表尾，不重排、不插行。

---

## 待处理

按**风险**分档；`plan.md` 按**时机**分档（P1–P4）。新问题先取 `rf-next` 编号再入档。

待处理 0 项（H1 0 项、H2 1 项进行中）。

### H1 — 高风险：不做的风险高（尽快执行）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

| # | 问题 | 修复方向 | 依据 | 状态 |
| --- | --- | --- | --- | --- |
| rf-476 | 最新单章复评 recheck74 三评 68.0/71.6/74.7（均值 71.4，目标 ≥80，未达）：系统地图仍偏单薄（图 3-1 单包+3 类型框，与图 3-2 信息重叠）；§3.5.2 事实表 `<br>` 大单元格可读性差；Commit 外公开入口深度不均；模板残留与个别坐标口径仍需清理 | 按 `plan-152`/`plan-148` 继续在工具链与模板层收口：图/表结构重做、非核心入口叙事补齐、跨节单源去重与内容层门禁回归；完成后由 `plan-148` 复评 | `data/tmp/plan148-recheck74/reviews/` | 进行中 |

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
| rf-478 | CI 在第二本书入库后全红：三个 workflow 解析活动书时无 `.active`、两本书歧义即拒绝（`books 里有 2 本书…用 --book 指定`），自 boltdb 书入库起所有推送均红 | workflow 显式钉 `BOOK_ROOT`：工具链 CI 钉参照书 h2，两本书各自的内容 workflow 钉各自书 | `.github/workflows/{bookwright,book-h2-source-code-analysis-content,book-boltdb-source-code-analysis-content}.yml` | 已修复 |
| rf-479 | `chapter_body.py` 逼近预算，模块版图与核心类型两个表格式附录（`_map_sections` 133 行）与散文小节挤在一处 | 拆出 `ingest/chapter_map.py`（`map_sections` + `_map_intro`/`_package_table`/`_type_blocks`/`_empty_sections`，依赖经 `mod` 传入与 `chapter_body_tail` 同模式），`chapter_body._map_sections` 改为薄委派；`chapter_body.py` 826 行，无超长函数新增；同步文件夹地图与登记行 | `src/python/ingest/chapter_map.py`、`src/python/ingest/chapter_body.py`、`src/test/test_ingest_chapters_sections.py` 等 109 项 | 已修复 |
| rf-480 | `audit/script_contract.py` 的 `library` 免检清单硬编码 60 余条模块路径，每拆一个新库模块都要改审计表，属维护债务 | 改为形状规则：只定义名字（函数/类/常量）或只做导入的模块即库模块免检，无任何绑定且不执行才判「无入口」；免检清单整段删除；补回归 | `src/python/audit/script_contract.py`、`src/test/test_audit_script_contract.py`（16 项） | 已修复 |
| rf-477 | pre-push mixed 档在同日已有 `logs/check-mixed-<日期>.log` 时重写该文件，被 `_fsutil` 仓库写守卫判红（首次创建放行、重写判红），推送被拒；删当日日志后重推即过 | conftest 的豁免正则未接受 `tree/` 前缀（树快照路径带前缀），把当日自己的 `check-<mode>-<date>.{log,jsonl}` 误当泄漏；抽取 `_isolation.strip_runner_reports` 并接受前缀，补回归 | `src/test/_isolation.py`、`src/test/conftest.py`、`src/test/test_isolation.py` | 已修复 |
| rf-482 | `managed` 设置方/坐标缺失、委托与守卫句拼接错位、表达式缺调用括号、`Tx.WriteTo` 漏第二 meta 页与 checksum | 工具链/模板层补齐并以回归锁定 | 已提交工具链整改 | 已修复 |
| rf-483 | `Tx.init` 解引用赋值漏行、外部依赖计数与「另 N 个」不符 | 写目标支持解引用；外部依赖全量计数；补回归 | 已提交工具链整改 | 已修复 |
| rf-484 | Commit 主链多节复述，散文缺少增量 | 生成侧跨节去重与主链单源引用；补回归 | 已提交工具链整改 | 已修复 |
| rf-485 | 确定性事实失准、空壳要点/重复题/低价值摘录、实参求值混入主干、图引用形式 | 事实生成、模板与内容合同整改并补回归 | 已提交工具链整改 | 已修复 |
| rf-486 | section 草稿复述提示词被合同拒收 | 提示词与合同口径对齐，禁止复述提示词元话术 | 已提交提示词/合同整改 | 已修复 |
| rf-487 | summary 提示词与合同对无坐标取舍句自相矛盾 | summary 只要求机制主线与不变量，禁止无坐标取舍句 | 已提交提示词/合同整改 | 已修复 |
| rf-488 | CI `file_length` 超长函数棘轮在 h2 书基线判红 | 拆分/压缩超长函数到阈值内，不抬高基线 | 已提交工具链整改 | 已修复 |
| rf-489 | 分支无调用时渲染空槽「该条件下调用 ；」 | 分支按源码 `return`/`panic` 文本渲染行为，并新增空槽门禁 | 已提交工具链整改 | 已修复 |
| rf-490 | 术语/跨章索引按子串匹配导致 `TxStats` 误抽出 `Stats` | 术语与索引按整词 token 边界匹配，补负面测试 | 已提交工具链整改 | 已修复 |
| rf-491 | 结构图字段条目硬断行、并列树形连接符误用 | 字段/方法引用按条目边界换行，树形连接符按全局兄弟序号生成 | 已提交工具链整改 | 已修复 |
| rf-492 | 实现行写成「源码跨度」、路径计数口径未对账 | 统一实现行口径并核对路径统计/剔除说明 | 已提交工具链整改 | 已修复 |
| rf-493 | 付费预检漏静态 schema，带病配置放行付费调用 | 付费前预检加入 style 阈值 fallback 校验并补回归 | 已提交工具链整改 | 已修复 |
| rf-494 | recheck66/67：误导断言与空壳/模板残留、图 3-2 漏边与标签误写 | 修正通用误称、去空壳小节、补图边与调用协作者标签、补回归 | 已提交工具链整改 | 已修复 |
| rf-495 | 经典设计叙事深度不足，多为注释复述 | 源码结构事件驱动「问题/选择/不变量/失效后果/坐标」叙事并补回归 | 已提交工具链整改 | 已修复 |
| rf-496 | 公开入口覆盖失衡：非核心入口只有表行，批量赋值过细 | 为非核心公开入口生成行为段，压缩批量赋值并补回归 | 已提交工具链整改 | 已修复 |
| rf-497 | 同一事实跨节反复出现，缺跨节事实单源 | 跨节事实单源引用与重复事实句去重落地，补回归 | 已提交工具链整改 | 已修复 |
| rf-498 | 模板腔/内部行话，练习与检查清单重复且列名不符 | 练习与清单按证据去重、列名对齐真实表列、行话替换为读者语言 | 已提交工具链整改 | 已修复 |
| rf-499 | 内容层门禁缺位（重复事实/入口覆盖/悬空指向/重复图示） | 新增四类检测器并接入 `book_quality`，阈值走 `style.json [quality]` | 已提交工具链整改 | 已修复 |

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
