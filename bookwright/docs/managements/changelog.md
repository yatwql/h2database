# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

## [0.10-dev]

- **单章复评整改（plan-148/plan-152，rf-494～rf-499）**：按评审缺陷分别立项并落实——经典设计叙事改为源码结构事件驱动的「问题/选择/不变量/失效后果/坐标」型段落（rf-495）；为非核心公开入口生成行为段并把批量字段赋值压缩为概要与坐标（rf-496）；延伸思考与检查清单按证据坐标去重、列名与真实表列对齐，清理内部行话（rf-498）；新增内容层门禁（跨节重复事实句、公开入口叙事覆盖率、悬空指向、重复图示）并接入 `book_quality`，阈值走 `style.json [quality]`（rf-499）；
  同时修复 LLM 提示词与合同冲突（section 提示词不再要求描述摘录本身，消除拒收）；narrative 场景 temperature 归零；补充 style 阈值 fallback 的付费预检（rf-493）；小结/架构图/风险要点/路径计数口径补齐。最新复评 recheck74 三评 68.0/71.6/74.7（均值 71.4、极差 6.7，目标 ≥80），门禁 12/12；rf-497 跨节事实单源与去重已完成（`lib/_prose_dedupe.py` 跨节事实句去重与设计单源引用）。

- **单章复评缺陷整改（plan-148/plan-152，rf-489～rf-493）**：分支无调用时按源码 `return`/`panic` 文本渲染行为，消除「该条件下调用 ；」空槽并新增 `empty_branch_call_sentence` 门禁；术语与跨章索引按整词 token 边界匹配（排除 `Tx.Stats` 这类成员短名），`TxStats` 不再被抽出 `Stats`；结构图字段条目按显示宽度在条目边界换行、树形连接符按全局兄弟序号生成；实现行口径改写并统一路径计数口径；取舍节不再重复类型坐标、删去空壳小节与低信息量摘录，机制总览去除与流程节重复的步骤链并给 LLM 改写设长度上限，小结改为实质结论；付费预检加入 style 阈值 fallback 校验，带病配置在付费前即被拒绝。recheck66 三评 64.2/74.7/73.7（均值 70.9，较 recheck65 +1.1），recheck67 复评 65.3/64.2（均值 64.8），仍低于 ≥80，剩余缺陷见 `rf-476` 与 `plan-152`。

- **单章复评与生成器整改（plan-148/plan-152，rf-481～rf-486）**：recheck53–57 暴露的问题在工具链与模板层收口——坐标裁剪回洗空槽、步骤链跨节去重并保护事实计数块、Go 失败返回抽取；机制/流程事实展示调用实参与方法签名，`Tx.init` 解引用赋值 `*tx.root.bucket = tx.meta.root` 不再漏行，`TxStats` 类型分布与 grow/rollback 坐标按源码事件生成；结构图字段引用只取直接字段、单包分层图补外部依赖计数、图 3-3 实参求值降为步骤注记；确定性流程/源码精读不再整段复述 Commit 主链；提示词模板禁止复述“注释摘要”等元话术，修复 recheck57 拒收（rf-486）。最新有效复评 recheck56 三评 71.6/67.4/77.9（均值 72.3，目标 ≥80），recheck58 复评在办。
- **文档口径与结构对齐**：testplan、requirements、technical、benchmark-rubric、folder、DESIGN-TUI、archive/README 与各手册按代码实际行为校正（解释器解析、门禁档位、P2 阻塞、PDF/Type3 预算、评分八维/七维折算、TUI 菜单与输出契约、`--topic` 台账行为等）；`docs_archive.py` 截图日期改用北京时间；拆分 `design_walkthrough`/`chapter_path_refs`/`source_units`/`chapter_map`/`narrative_structure` 等超长模块并同步 folder 地图；台账去除多轮复盘痕迹，rf-476 合并 rf-481，更新至最新状态。

- **plan-142 机制段模型重写与单章生成架构**：按章节单元 selector 隔离 units/paths/mechanisms/core targets/template context，跨单元被调改为有向证据注入；机制 prompt 注入完整赋值右值、条件/分支、失败与恢复、持久化/校验/清理顺序、声明坐标与单一计数；机制总览/流程/取舍叙述由 LLM 重写，确定性深读改为事实/坐标证据表；`_prose_rules`/`_llm_contract` 新增截断引文、跨章符号、计数冲突、必需事实覆盖与跨章/术语表占位校验，拒绝计数回退并可离线回放；`analyze`/`book_benchmark` 增加通用 `--chapter` 单章路径（共享 state/inventory/outline 不变）。新增/更新 selector 隔离、事实注入覆盖、契约/回放、单章路径单测；未消耗付费额度。

- **plan-143 单章试点验证协议与评审包自包含**：`audit/review_packet.py --chapter` 增加自包含只读单章评审包（目标章、书末术语表、被明确引用章节快照、书级地图/目录、坐标源码快照与输入 sha256 清单），白名单输入不读基准报告/自动分/他评；`benchmark-rubric.md` 定义单章诊断与整书终验两级验收、双评审流程、折算与记录模板；只读复核区分测量偏差与真实缺陷并记录 64.2/100 可比基线；新增单测与文档门禁通过，未消耗付费额度。

- **plan-144 受控单章运行与批次预算治理**：`lib/_runscope.py` 统一章作用域、预算与追加式账目，`lib/_llm.py` 在每次调用前检查预算/失败账目与章作用域（域外或超限拒绝且不触发 provider，单次失败不自动重试并记录原因）；`audit/paid_gate.py`/`core/book_benchmark.py` 增加通用 `--chapter` 作用域、`--budget`/`--ledger`，报告记录作用域与受影响文件；新增 `core/controlled_run.py` 批次（离线闸门→受控单章运行→12/12 检查→自包含评审包→`data/tmp/controlled-runs/` 报告/账目，`run-long` 后台一次收结论），预算配置登记在 `llm_settings.json [budget]`；新增拒绝路径零调用、单次失败不重试、作用域与批次可重复性单测；未产生付费调用。

- **plan-135 盲评缺口整改：机制深度、图示与自洽性**：`audit/quality_defects.py` 五项缺陷检查（分层图缺边/空壳、类型表计数、小节编号、术语占位、跨节模板）并入 `book_claims` 跨节模板统计；`figurequality` 计入/豁免分层图入向边；`file_length` 收敛（超限源码文件拆出 `arch_wiring`/`chapter_body_tail`/`_java_lex`/`outline_targets`/`_mechanism_depth`/`design_excerpts`/`actions_dispatch`，超长函数棘轮只降）；摘录上限封顶（`generation.max_excerpt_lines`）；离线 QA 修复（文本索引围栏 id、单元索引行校验真实单元名、练习题干折行保护、术语表限定名覆盖成员短名）。剩余项见 `rf-476` 与 `plan-152`。

- **plan-118 陌生仓库成书质量基准**：5 语料并发确定性基线跑通，机制链与读者失败读数（`mechanism_paths`/`mechanism_steps`/`mechanism_sinks`、坐标密度、空壳图、重复摘录、机制关键词）进入 `metrics.quality`；标题与跨章引用空格规整、图示门禁嵌套围栏、Go 测试依赖计数与误区续行误判修正；单章两级口径与 64.2/100 可比基线可用。

- **plan-128 参照标定的机制优先成书方法重置**：`ingest/reference_brief.py` 从调用图/单元/路径/事实派生机制与领域优先级及 `expected_sections`/`diagram_types`；`chapter_body` 按参照骨架重排章节（机制总览开篇、图与表作证据跟随、支撑附录降级并保持编号连续）；`design_fallbacks` 流程叙事以机制档案先行；`narrative_plan`/`narrative_figures` 产出结构化图与短标题；句长与重复句按句级保护与去重（`_prose_format`/`_prose_dedupe`/`_sentences`）；`templates.toml` 图题/图注/叙事小节模板化（当时模板包版本 9，现行默认版本见 `src/python/lib/_defaults/template-version.json`，`template_sync` 迁移存量书）；`book_quality`/`book_benchmark` 采集叙述、形态、机制覆盖与就绪读数；`chapter_groups`/`back_index`/`back_glossary` 支撑分章、层级索引与术语表。付费复跑与双盲验收按 `plan-128` 的验收执行。

- **单章复评闭环整改（`plan-148`/`plan-152`，rf-472/473/474/476）**：单章评审包与受控重建跑通后，评审暴露的生成缺陷逐项在工具链层收口：架构段与取舍段改为确定性产出（模型只写总览与流程），后置长文评审任务集收窄为 flows；`trim_citation_wall` 只删纯坐标括号组并支持 en dash 区间，`dedupe_step_sentences` 在定稿草稿上按坐标集去重；机制事实表分块行数放宽、路径表表前披露总数/去重数/列出条数；读者视图按出现位置剥离 longform 标记，句子截断按句界（拉丁句末只在词尾切句，取反 `!` 与 `!=` 不再被当句末）；`repair_call_brackets` 为缺右括号的句末补齐；评审回稿不可读时按同上下文有界重问并记账 `repair_of`；误区句不变量类型按实际种类标注；取舍段注入注释级依据与不变量原文；模板句、残句与延伸题去重；`design_lifecycle` 抽取受管标记、锁契约与脏页缓存读路径；单节坐标密度上限默认 50→90。子句切分不再切 `!=`、条件黏连补回否定、前向指路只给导出类型、单包分层图改包内协作者图、结构图补 `Tx→freelist` 协作边、实质段压缩为指引、机制事实同动作合并坐标、摘录按被摘符号定导语并补齐闭合括号、长文应用后跑跨节去重。跨节步骤链去重、量化口径改写为实现行、结构图边树与字段/方法引用分列、条件从句续接、思考题可判定、摘录优先声明处并跳过转发壳。最新复评读数（recheck56 三评 71.6/67.4/77.9，均值 72.3，目标线 ≥80）与剩余缺陷见 `plan-148`/`plan-152` 现状与 `rf-476`。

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
