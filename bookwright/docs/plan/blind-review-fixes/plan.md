# 盲评暴露的生成事实一致性与版面质量整改（plan-125）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**计划 125**——整改 plan-119 双盲人工评分暴露的生成书事实、图表、引用、索引/术语与模板质量问题。
>
> **状态：进行中**（已落地见下「整改结果」；两次完整 LLM 受控复跑已完成并备好新盲评包；仍开：两名独立盲评复评 ≥80，以及 A 长文草稿契约误拒与残留摘要截断的修复。）

## 现状

plan-119 两名独立盲评者对 boltdb A/B 书稿评分为 41.0/95 与 47/95（远低于 80 阈值），架构准确性/覆盖/图示/样板维度低于门槛：包/文件行数章间矛盾且以单元跨度冒充文件行数、测试文件计入源码规模、依赖方向断言与图相反、LLM 精读虚构组件机制、正文方法坐标错配、长文句中截断与模板段逐章重复、`职责一句话`占位、`back/index.md` 空壳、`glossary.md` 不完整、图表类型/API 计数矛盾。

## 动作

统一源码规模口径并排除/单列测试文件；修正依赖方向与角色文案；用完整方法体证据约束 LLM 精读与引用，检测截断句；去重/替换跨章模板段；生成完整索引与中文术语释义；修正类型/函数/常量分类与公开入口计数一致；补回归测试与复评脚本。

## 验收

盲评缺陷逐项关闭并留证据/测试；两次完整 LLM 构建与两名独立盲评复评总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3，自动门禁与稳定性通过。

## 事实位

`docs/plan/blind-review-fixes/`。


## 整改结果（2026-12-19 北京时间）

- **源码规模与测试排除**：`Analyzer.analyze` 按 `lib/_sourceclass` 排除 `*_test.go`/测试路径与测试包，生产清单单列 `test_totals` 与 `file_lines`；boltdb 生产规模由 34 文件/12,460 行（含 `bolt_test` 6 文件、`main_test.go` 356 行）收敛为 24 文件/6,305 行（`bolt` 23 文件/4,564 行、`cmd/bolt` 1 文件/1,741 行，测试 10 文件/6,155 行单列）；outline 单元拆分章保留实际包行数/文件数（`selected_lines` 单列），图示与总览同一口径；图示文件卡片改用真实 `file_lines`（boltdb 示例 `db.go` 1,038 行而非单元跨度）。
- **依赖方向与角色**：`source_model.dependency_profiles` 从全局包图计算项目内出边、反向依赖、fan_in 与角色；章节证据/提示词/表格使用全局结果，`cmd/bolt` 稳定为入口层、`bolt` 为基础层（被 `cmd/bolt` 依赖 1 处），标准库/第三方导入单列且不计入项目内耦合；图示/总览/依赖表区分项目内三列（出边、反向、外部）。
- **LLM 证据与锚点**：`evidence_for_unit` 将方法符号绑定到方法定义行、类型声明行单列为 `declaration_anchor`；`_excerpt.complete_span/complete_block` 取完整方法/声明体（花括号/缩进平衡，未闭合返回空）；walkthrough/design/flows/tradeoffs 提示词附完整源码节选并要求「节选未展示的行为不得推测、名称须出现在事实或节选中」；契约新增未知标识符、未闭合括号/反引号、句末边界、缺少源码节选校验，截断只在完整句边界进行，无完整句或节选不足时回退确定性文本；章节头单元始终有确定性精读段。
- **版式与文案**：移除 `职责一句话` 占位与「其中多为类型族与样板」「前者偏实现，后者偏编排」等逐章模板句，设计权衡/常见误区/深读要点/本章视角/阅读检查清单/延伸思考/本章小结改为本章单元、坐标、文件行数与依赖计数驱动；类型/函数/常量分表，公开入口计数与 §3.3 入口清单一致；`_prose_format`/`_sentences` 保护括号与点号标识符/列表序号，避免句中截断与错断。
- **索引与术语**：新增 `ingest/back_index.py` 从章节标题与 outline 包/单元/API 生成层级索引（主条目 163、子条目 92、参见 43，满足 `index_main_min/sub_min/see_also_min` 与 `index_xrefs`），保留人工条目且幂等；`back_glossary.py` 释义改中文事实定义（类型/函数/常量结构、声明坐标、公开入口、源码注释），术语含 `Type.method` 与包事实，boltdb 由 40 条增至 128 条（门禁 ≥60、每章 ≥5）。
- **验证**：新增 `test_ingest_go_scale.py`、`test_ingest_back_index.py`、`test_ingest_chapter_consistency.py`、`test_lib_excerpt_complete.py` 与 `test_lib_llm_contract.py` 证据契约用例；boltdb 书确定性重生成后 `structure` 51/51、`index_xrefs` 0 issues、`source_refs` 586/586、`book_score` 100、`book_quality` problems 0；确定性基准 r9（`data/tmp/benchmarks/plan125-r9-{boltdb,c,rust,retype}.json`）四语料覆盖 100%、门禁 10/10、`book_score` 100（retype 96.2→100），质量 `problems` 0。
- **真实 provider 两次 LLM 复跑（2026-12-19 北京时间）**：用当前工作树按 plan-119 同一命令执行 `plan125-llm-a|b`，报告 `data/tmp/benchmarks/plan125-llm-{a,b}.json`（原始 `-longform.json`/`-usage.jsonl`/`-ledger.jsonl` 同目录），手稿副本 `data/tmp/plan125-book-{a,b}/`，盲评包 `data/tmp/plan125-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`；映射只在包外 `data/tmp/plan125-blind-mapping.json`）。读数：A 5/5 章、2,037 非空行（1,177/527）、129 小节/18 图/39 表、678 坐标、覆盖 100%（2/26/90）、`book_score` 100、门禁 10/11（`longform_rounds` 退出 1）、72 行/78,002 token/¥1.108679/145.896s、长文 6 任务/21 调用/48 findings/1 error；B 5/5 章、2,054 非空行（1,194/527）、129/18/39、700 坐标、覆盖 100%、`book_score` 100、门禁 11/11、75 行/51,206 token/¥0.982349/151.516s、长文 6/24/69 findings/0 errors。两次均默认 `deepseek-main`/`deepseek-v4-flash`、0 失败行；质量 problems 0/0、平均句长 39.2/39.8、术语最少/总 28/199 与 25/202。盲评缺陷复核：旧行数错值 0 处、规模统一 24 文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741）、正文 0 处测试污染、依赖角色与图一致（`bolt` 基础层被依赖 1 处、`cmd/bolt` 入口层依赖 `bolt`）、方法锚点与 `source_refs` 636/636 与 658/658 可核、`职责一句话` 0 处、索引 A/B 均 160 主/92 子/41 参见且 `index_xrefs` 0 issues、术语表 134/131 条、公开入口 90=覆盖 API 90。
- **仍开**：① 两名独立盲评者按 `benchmark-rubric.md` 对 `data/tmp/plan125-blind/` 重新评分（目标总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3）；② A 的 `longform_rounds` 因真实标识符 `freelist.pending` 被契约判未知而失败，生成阶段也有 `Tx.Commit`/`sort.Interface`/`flag.FlagSet`/`BenchCommand.Run` 等真实标识符被拒，两次门禁 10/11 与 11/11 不一致；③ 确定性摘要仍残留 `databas…`/`alloca…`/`… been …。` 词中截断与 10 处 `：—` 职责占位；④ 句长/重复比相对 plan-119 上升（平均句长 39.2/39.8 vs 32.1/32.3；重复句 1.3%/1.1% vs 0.4%），A/B prompt token 与费用差异较大。
