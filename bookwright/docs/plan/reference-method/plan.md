# 参照标定的机制优先成书方法（plan-128）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**计划 128**——以参照书结构为外部标定，把「补丁式修缺陷」换成「机制优先成书 + 两层验证」的方法论重置；本文件记录方法、分阶段路线与验收。
>
> **状态：进行中**（已落地：`ingest/reference_brief.py` 参照目标 schema、章内机制优先章节骨架与确定性机制总览、通用提示词/模板与配置登记、`book_quality` 叙述/结构比与评审批阅就绪度读数、五语料确定性基准、句界去重与引文保护/机制多链与落点分组/未注释单元事实化；仍开：按参照剖面推进章节结构与形态读数（推进顺序见下）、两次完整 LLM 复跑与独立盲评 ≥80、旧书模板迁移、生成契约残余误拒复核、H2 平均句长 48.0 高于 45 的评估。）

## 方法取舍

在旧骨架上追加表格、索引、事实块与禁令，会把机制叙事挤到后半段，读者先看到清单、后看到解释；事实与坐标越全，篇幅、重复与模板感也越高。

方法取舍是换生成目标与验证方式：先给每章一个参照书级别的目标形态，再让生成器按机制组织内容，把表格与图示降为支撑附录；验证分两层——提交前用快断言守住机制叙事、坐标、一致性、样板与比例，评审节点再用独立盲评判定是否达到读者质量。

## 参照目标（外部标定，不进入运行时）

参照书只作为外部校准样例，**不写入工具链、不在运行时读取**：H2 参考书（`books/h2-source-code-analysis`，只读）的章节骨架按读者问题组织——开篇先讲全书/本章整体图景与设计哲学，再按组件职责、数据结构、算法/流程、设计权衡与风险展开，图与表紧跟所解释的机制、而不是先于解释，章节收尾是导读/小结/误区/延伸思考/延展阅读。

参照剖面（用于对照形态，不追行数）：14 章、147 个二级节、402 个三级节、36,640 非空行；单个机制小节按「核心描述 → 结构/布局 → 流程/状态 → 实现位置 → 应用场景 → 优缺点 → 设计权衡」分层；图紧跟解释步骤，代码围栏密度高（如 ch9 166 个）。

据此抽象出通用参照目标 schema（`ingest/reference_brief.py`，所有字段来自 `source_model`/`outline`/章节证据，无书名、仓库名、语言名）：

- **机制/领域优先级**：从调用图连通簇、类型 owner 与多跳路径得到机制档案（入口、主调用链、落点、不变量/失败、摘录），按路径数/跳数/落点/约束排序；与实质单元、包角色一起形成优先级清单。
- **数据结构**：按规模与调用关联排序的实质类型/函数，带声明坐标、公开入口数与源码摘要。
- **关键流程**：代表性调用路径（入口→中间步骤→落点与坐标）。
- **经典设计与风险**：从分层角色、多跳协作、数据结构与约束/失败坐标生成可核对的设计取舍条目；风险清单合并不变量与失败入口并按是否落在主机制文件排序。
- **章节结构期望**：`expected_sections` 固定为「叙事在前、支撑附录在后」——机制总览、经典设计与风险要点、关键流程与协作机制、经典设计与权衡、深读要点，随后才是全书架构总览（仅首章）、模块版图、核心类型、关键 API 与源码坐标、阅读路径、依赖方向、常见误区、术语对照、小结/延伸思考/检查清单/跨章索引/延展阅读。
- **图示类型**：`diagram_types` 声明 `architecture-map` / `data-model` / `call-flow`（及首章 overview 三类）各自支撑哪一节，图只作支撑。

## 机制优先写作与生成链路

- **章节组装**（`ingest/chapter_body.py` 按 `reference_brief.section_order` 顺序编号）：每章 `1.1 机制总览` 先由参照 brief 生成确定性叙事（组件做什么、机制调用链与落点、依赖边界、经典设计、不变量与失败坐标）；随后是三条长文叙事小节（`architecture` / `flows` / `tradeoffs`，各自保留生成块与长文任务名）与源码精读。包表、类型表、API 坐标、失败/调用路径/不变量证据表、依赖表与图示全部移到后半段作为支撑附录，小节编号仍连续。
- **确定性回退**：`design_fallbacks` 的流程叙事改为机制档案先行（机制调用链、落点、约束），再给路径/单元/依赖/风险；无 LLM 时仍以真实符号与 `文件:行号` 组织段落，不输出模板占位或截断句。
- **跨件引用**：术语表、索引、练习提示、小结与深读对坐标/类型附录的 `§` 引用统一经 `reference_brief.section_ref` 计算，随骨架编号走。
- **规划证据**：`chapter_plan` 的规划提示证据增加 `reference_brief`（优先级、机制、数据结构、关键流程、期望小节与图示类型），提示词按机制/职责域分组并要求叙事在前、附录在后。
- **提示词与模板**：`data/language/zh.json` 与打包默认语言包同步改写 `lead`/`summary`/`section`/`architecture`/`flows`/`tradeoffs`/`plan`，明确机制优先叙事、坐标依据与「表图只作支撑」；`templates.toml` 同步改写机制优先引言并新增 `mechanism_overview_intro`，`deep_dive` 使用 `{api_ref}` 指向坐标附录（打包模板版本 7）。
- **配置登记**：`style.json` 新增 `generation.max_mechanism_overviews`、`quality.narrative_ratio_min`、`quality.mechanism_sections_min`（默认 `0` = 只报数，正数才判失败），`config-schema.json`、`style_schema`、用户配置手册同步登记；默认值与树级配置同步。

## 两层验证

1. **快层（提交前，无 LLM）**：`src/test/test_ingest_reference_method.py` 等窄测试断言——首节为机制总览且含真实符号/坐标、叙事小节先于支撑附录、机制小节数量与叙述/表格比例、无模板句/截断/占位、确定性渲染零模型调用；`book_quality` 输出 `narrative_metrics`（叙述行/结构行/表格行/图块行/叙述比）、`mechanism_sections` 计数与 `reviewer_readiness` 复合读数；基准报告 `metrics.quality.readings.narrative` 与 `reviewer_readiness` 同步输出；默认阈值 0 只报数，书声明正数时进入 `book_quality` 问题清单；另按参照剖面加形态读数（三级节/章、代码围栏/章、机制子节数、标题模式、模板重复率、同章跨节重复率）。
2. **评审节点层（独立盲评）**：沿用 `benchmark-rubric.md` 的匿名双盲协议，两次同代码完整 LLM 构建 + 两名独立评审者；门槛不变：总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3，另核机制优先叙事是否真正进入 LLM 长文而非只靠确定性骨架。盲评前先用参照样校准量表——校准样评不过 80 先修量表/材料。

## 参照剖面与分阶段路线

- **目标形态**：章按主题/机制域组织（架构总览、模块边界、关键流程、数据与算法、持久化、并发、工具入口等由证据派生），不再每包一章；每章内一个机制一节，按「核心描述 → 结构/布局 → 流程/状态 → 实现位置 → 应用场景 → 优缺点 → 设计权衡」分层展开，配带解释的图或短代码片段与坐标；证据表收编为章末 1–2 个附录节 + 全书索引；固定收尾为小结/误区/延伸思考/延展阅读，内容逐章不同并引用真实符号与坐标；正文以中文解释与因果取舍为主，源码注释只入短引或证据附录。
- **量具先于改造**：先对 H2 参照书跑现有门禁与读数，记录参照剖面，并校准盲评量表。
- **推进顺序与出口**（均归 plan-128）：① 参照读数与门槛定稿（零模型成本）→ ② boltdb 确定性原型达到参照区间且快层绿 → ③ 五语料确定性对照无回归 → ④ 新测试与文档/配置门禁全绿 → 才进入两次 LLM 复跑 + 校准后的独立盲评。任何一步不达标不进入下一步。
- **预算**：模型预算只在上述第 ④ 步之后花，两次复跑合计上限在开跑前写进实验记录；确定性阶段只用本地算力。重建/重排版类缺陷先用确定性改动修，确定性读数达标前不花模型钱。
- **边界**：结构改造只走生成路径，旧书模板迁移另开条目；参照书只读，不写入工具链代码、配置或本书手稿；`src/python/` 不出现参照书/仓库/章节名。

## 参照读数与形态区间

参照书基准（只读，不参与门禁结论）：`core/book_benchmark.py --book books/h2-source-code-analysis --out data/tmp/benchmarks/plan128-h2-reference.json`——13/13 章、36,640 非空行、564 节、595 图、185 表；现有门禁 11/11 通过；`book_score` 45.0 因无 `source-inventory.json`（覆盖分量不可用）；质量读数：平均句长 39.6、重复句比 0.4%、长行 33、平均章长 2,818.5（99–4,487）、术语最少 28/总 769、叙述/结构比 0.164（各章 0.078–0.331）、`mechanism_sections` 0（按标题标签读，参照书用不同标题族，不是质量结论）。

形态剖面（按章节文件均值，`data/tmp/benchmarks/plan128-shape-profile.json`）：

| 对象 | 文件 | 非空行/章 | 二级节/章 | 三级节/章 | 代码围栏/章 | 表行/章 | 叙述/结构比 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 参照书 H2 | 13（含 2 附录） | 2,818.5 | 11.31 | 30.92 | 74.92 | 120.38 | 0.16 |
| 生成书 boltdb（当前确定性） | 6 | 460.8 | 24.17 | 2.0 | 5.17 | 52.5 | 0.55 |

**形态区间（生成稿目标，按参照方向，不追总行数）**：二级节 6–14/章；三级节 ≥10/章（参照 30.92）；代码/图示围栏 ≥10/章（参照 74.92）；表行 ≤130/章；平均句长 35–45；重复句比 ≤1%；章均无 <150 非空行薄章。**不采纳为参照区间**：`narrative_ratio` 与 `mechanism_sections`——参照书为图/代码密集（0.164）、标题族不同（0），现有量具对人工参照书失真，只保留为生成稿内部基线；评审就绪度改用上述结构形状读数（或校准量表后重定）。评分量表校准待两名独立评审者对参照样评分；未评分前不启动 LLM 复跑与盲评（零模型成本）。

## 当前确定性读数

命令：`core/book_benchmark.py --scaffold --source <树> --slug plan129-after-<语料> --language <lang> --generate deterministic --out data/tmp/benchmarks/plan129-after-<语料>.json`（H2 脚手架加 `--package-prefix org.h2`）。

| 语料 | 门禁 | 非空行 | 平均句长 | 重复句比 | 长行 | 叙述/结构比 | 机制小节 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| boltdb | 11/11 | 2,792 | 39.1 | 2.1% | 0 | 0.551 | 30 |
| C | 11/11 | 1,134 | 35.1 | 1.4% | 0 | 0.518 | 10 |
| Rust | 11/11 | 3,516 | 40.8 | 1.0% | 0 | 0.589 | 35 |
| retype | 11/11 | 2,857 | 38.2 | 0.8% | 0 | 0.603 | 30 |
| H2（脚手架） | 11/11 | 23,606 | 48.0 | 2.0% | 0 | 0.700 | 165 |

读数说明：基准报告 `metrics.shape` 输出每章均值的非空行/二级节/三级节/代码围栏/表行（`metrics.counts` 含 `level2`/`level3`/`fences`）；小节标题层级修正、机制叙事子标题/源码摘录模板化与章末支撑尾节归组后 boltdb 确定性形态达标：二级节 12.17/章、三级节 25.0/章、围栏 10.33/章、表行 52.33/章、平均句长 39.1（`data/tmp/benchmarks/plan128-shape-edit4.json`，`book_score` 100、门禁 11/11）；重复句比 0.9%（目标 ≤1%，`data/tmp/benchmarks/plan128-dup4.json`）；五语料 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11；H2 平均句长 48.0 仍高于 `avg_sentence_bad=45`（只报问题不阻断），重复句比 2.0% 远低于阈值；机制小节数与图/表数不变。

## 两次 LLM 复跑读数（boltdb，真实 provider，2026-12-20 北京时间）

命令：`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan128-llm-<a|b> --work-root data/tmp/bench-books --language go --generate llm --out data/tmp/benchmarks/plan128-llm-<a|b>.json`；手稿副本 `data/tmp/plan128-book-{a,b}/`，汇总 `data/tmp/plan128-{a,b}-{summary,key,quality}.json`，匿名盲评包 `data/tmp/plan128-blind/`（映射包外 `data/tmp/plan128-blind-mapping.json`）。

| 运行 | 章/非空行 | 形态（二/三级节·围栏） | 平均句长/重复比/叙述比 | `book_score` | 门禁 | 长文（任务/调用/拒绝/errors/findings） | 草稿接受 | 费用 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6 / 3,905 | 12.17 / 25.0 · 10.33 | 36.0 / 0.4% / 0.447 | 100 | 12/12 | 6 / 24 / 0 / 0 / 90 | 79/80 | ¥2.007497 |
| B | 6 / 3,911 | 12.17 / 25.0 · 10.33 | 35.7 / 0.4% / 0.447 | 100 | 12/12 | 6 / 24 / 0 / 0 / 78 | 79/80 | ¥2.507038 |

两次均覆盖 100%、`book_consistency` 0 矛盾、`source_refs` 全过；两次总费用约 ¥4.51。

**盲评复评（两名独立评审，量表校准未通过，结论作诊断）**：A/B 两包均为 64/95（67.4/100），低于 80 门槛（原始表 `data/tmp/plan128-blind/reviews/reviewer-{1,2}.md`）。维度下限全过（无 <2；架构 4、覆盖 3、样板 3），但共性问题集中在深度与可信度：核心机制始终只有坐标没有叙述（`node.split/splitTwo`、`rebalance`、`spill`、内联桶落盘、freelist 读写编码、`Commit` 的 rebalance→spill→free→allocate→write→grow→writeBack 顺序）；源码摘录多节重放、生成标记外露、反复「节选未展示/不能推断」对冲；每章重复声明「覆盖 1 个包、4,564 行」等包级统计，章边界过粗；ch2「事务日志」、cache 状态、ch4「页面引用计数」等表述与源码/前文冲突。自动侧满分与人工 67.4 的落差说明指标门禁仍量不到“能否据此讲清机制”。

## 校准包（待独立评审）

参照样评分量表校准包在 `data/tmp/plan128-calibration/`：`sample-a.md`/`sample-b.md`（参照手稿节选，只读）、`scores-template.md`、`README.md`（步骤与判据）。两名独立评审先按 `benchmark-rubric.md` 给参照样打分：总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3；不达先修量表，不进入生成书盲评。零模型成本。

**校准结果（修订后通过，rf-412 已修复）**：`benchmark-rubric.md` §2.2 统一成本维 N/A 口径、七维/95×100 折算与第三人复核；校准包换用强参照样第 3 章（前两评 80.0/84.2，三审 80.0）——均 ≥80、无维度 <2、架构/覆盖/样板 ≥3 → 校准通过；第 7 章弱样（82.1/78.9/三审 74.7）改列 `weak-diagnostic-sample-b.md` 诊断、不作合格判据。评审输出在 `data/tmp/plan128-calibration/reviews/`。此前 plan-128 生成书盲评（A/B 64/95）发生于校准通过前，按纪律只作诊断（结论仍为未达 80）。

## 仍开

- **机制主干叙事与重复摘要整改（plan-129）**：校准通过后最新独立盲评两名 63.2/67.4（`data/tmp/plan129-blind/reviews/`）仍失败：Commit 主干把失败分支 rollback/StrictMode Check 误作主链并漏 freelist.write/tx.write/writeMeta/close；freelist.allocate/node.spill/splitTwo/Bucket.spill/meta.validate/mmap 只列名；外依赖图跨章重复/路径图无中间跳/模板重述仍多；详见 `docs/plan/mechanism-narrative-depth/plan.md`。
- **按参照剖面推进结构与形态**：章按机制域重组、每机制一节分层展开、证据表收编附录、形态读数达到参照区间（按推进顺序执行）。
- **LLM 两次复跑 + 节点盲评**：两次完整 `--generate llm` 复跑记录草稿接受率、`longform_rounds`、成本与耗时，两名独立盲评按 rubric 评分达到门槛；观察机制总览与三条长文的信息是否重叠或重复（`_prose_dedupe` 只做行级去重）。
- **旧书模板迁移**：已完成——`template_sync` 对模板版本 <7 的书把 `deep_dive` 中旧固定引用 `§{num}.3` 迁移为角色引用 `{api_ref}`（`test_core_template_sync.py` 断言）。
- **生成契约残余**：`longform_rounds` 机制坐标白名单与生成契约对真实符号/绝对断言的少量误拒，需在 LLM 复跑中确认收敛。
- **H2 大仓长句**：句子上限 48→36 并把顿号纳入超限句切点后，生成脚手架 H2 33 章平均句长 48.0→43.4（低于 `avg_sentence_bad=45`，`data/tmp/benchmarks/plan128-h2-sent3.json`）；boltdb 平均句长 35.6、重复句比 1.0%。

## 验收

快层：新测试与相关单测绿、`ruff`/架构/文档/配置/文件长度/plan 门禁绿、确定性五语料基准记录完整；评审节点层：两次完整 LLM 复跑总分波动 ≤5、无新硬门禁失败，两名独立盲评总分 ≥80、无维度 <2、架构/覆盖 ≥3、样板 ≥3。

## 事实位

`docs/plan/reference-method/`；参照书基准 `data/tmp/benchmarks/plan128-h2-reference.json`、形态报告 `data/tmp/benchmarks/plan128-h2-shape.json` 与 `data/tmp/benchmarks/plan128-boltdb-current-shape.json`；确定性报告 `data/tmp/benchmarks/plan128-{before,after}-{boltdb,c,rust,h2}.json` 与 `data/tmp/benchmarks/plan129-{before,after}-{boltdb,c,rust,retype,h2}.json`；参照实现 `src/python/ingest/reference_brief.py`、`ingest/mechanism_dossier.py`、`ingest/chapter_body.py`、`ingest/design_fallbacks.py`；质量读数 `audit/book_quality.py`、`core/book_benchmark.py`；测试 `src/test/test_ingest_reference_method.py`、`test_lib_prose_dedupe.py`、`test_audit_book_consistency.py`、`test_core_book_benchmark.py`。
