# 陌生仓库成书质量基准与迭代打磨（plan-118）

> **状态：进行中**（最新 r7 确定性复跑、SkyWalking 压力语料与工具链自身 `src/python` 语料记录在“打磨后确定性全语料复跑与压力语料”小节；最后一批通用修复后仍需一次全量确定性复跑确认）——基准协议、自动报告工具、语料放置口径、人工评分表、首次 boltdb 受控实验与打磨修复、Go/Java/Python 中/大型语料确定性基线与 boltdb LLM 受控实验（含长文审稿）已完成；跨仓库 P0/P1 缺陷已修复并复跑六个确定性语料（全部覆盖 100% / `book_score` 100 / 9-9 门禁），C 真实验证树（`data/tmp/c`，3 个 `.c` 文件 / 3,148 `wc -l` 行）已完成端到端确定性基准与适配器修复（报告两次复跑一致）；boltdb 真实 provider LLM 受控复跑与 rubric 内部自评已完成（生成草稿接受 54/54、自动长文已触发但 review/high thinking 仍失败、兜底长文 6 任务/24 调用/86 findings、内部自评 78/100）；近期打磨已修复 provider 会话头/默认路由、thinking 高预算降级与重试、错误包零费用记账、类型声明行锚点、Go 依赖图与生成散文去重，boltdb/fastapi/django 确定性复跑仍为覆盖 100% / `book_score` 100 / 门禁 9/9；最新补充 provider 配置默认路由（`deepseek-main`）与字面量清理、真实 provider boltdb 完整 LLM 复跑（自动长文 94 findings/0 errors、门禁 10/10、82 行/113,270 token/¥1.926663/240s）、确定性 r6 回归与 Python 真实树 `data/tmp/python`（retype）验收（产物目录修剪后 20 包/139 文件/20,009 行，覆盖 100%/门禁 9/9、`book_score` 96.2）、练习去重/占位符号/依赖自匹配修复与 `book_quality` 读数入基准报告；新增 Rust 真实树 `data/tmp/rust`（toydb）验收与适配器修复（两次确定基准一致：7 章/2,928 非空行/1,089 坐标/覆盖 100%/`book_score` 100/门禁 10/10），`source_refs` 增路径后缀消歧并纳入基准门禁；plan-119 双盲人工评分未通过（41.0/95 与 47/95），plan-125 整改后已完成确定性 r9 四语料复跑与两次完整 LLM 复跑（`plan125-llm-{a,b}.json`，A 10/11 门禁、B 11/11 门禁）；plan-126/plan-127 已完成确定性 r12/r13 与两次完整 LLM 复跑（最新 `plan127-llm-{a,b}.json` 均 6 章/100% 覆盖/`book_score` 100/判定门禁 11/11，但两次 `longform_rounds` 因机制档案坐标未入 `anchors` 白名单致 6/6 长文草稿拒收，11/12；匿名盲评包 `data/tmp/plan127-blind/` 已备好），详见文末小节；仍开两名独立盲评者复评（待 blind re-score）、修复长文机制坐标白名单回归与 ch2–5 空依赖列表、生成契约残余误拒、超大章数/体积复核与 Python 2 章/污染误报/C 调用边等缺口。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**陌生仓库成书质量基准与迭代打磨的协议、读数与修复记录**——语料、自动报告、评分表与前后对照。

## 现状

工具链已有确定性的 `audit/book_score.py`（0–100 评分）与 `audit/source_coverage.py` 覆盖矩阵、`core/longform_rounds.py` 长文审稿修复编排，以及 CLI/TUI/Web 三渠道的 LLM 生成入口（plan-117 已把长文审稿接入 1-1/1-3 后置流程）。现新增通用基准工具 `core/book_benchmark.py`：对给定书根或源码树执行可选准备（脚手架/重建/模板同步/确定性或 LLM `analyze`），串联现有门禁与阈值读数，采集手稿结构/篇幅/图表计数、覆盖矩阵、评分分项、LLM 用量/token/费用、长文审稿报告与耗时，把结构化 JSON 写到 `data/tmp/benchmarks/<slug>-<timestamp>.json` 并打印摘要；退出码 0 全门禁通过、1 报告已写但有失败项/无手稿、2 用法或环境错误。确定性模式显式关闭书的 `[llm].ingest_prose` 后再运行并恢复，避免配置默认值把确定性基线变成模型调用。

人工评分维度、0–5 分锚点、权重、通过阈值、双盲流程与实验模板见 `docs/managements/benchmark-rubric.md`；语料快照只允许放在 `data/tmp/bench-corpora/<语言>/<仓库>-<提交>/`（已忽略），不入库、不把仓库名或章节名写进工具链。

首次 boltdb 受控实验（工具链 v0.10-dev，报告在 `data/tmp/benchmarks/`）：从 boltdb 源树脚手架生成临时书并确定性分析（两次独立构建），与当前 boltdb 书、H2 参照书对读。报告文件：

- `boltdb-fresh-20261219-013349.json`、`boltdb-fresh2-20261219-013349.json`：确定性新书两次复跑，`metrics` 逐项一致；5/5 章、2,018 非空行（总 2,882 行，叙述 731、代码 523）、163 小节、18 图、82 表（607 表行）、700 源码坐标；`book_score` 92.5/100（覆盖 32.5/40、跨章引用 20/20、空壳图 15/15、测试污染 15/15、深度 10/10）；门禁 8/9 通过（`source_coverage` 退出 1）；LLM 0 行、0 token、0 费用；总耗时约 3.0s。
- `boltdb-current-20261219-013349.json`：与新建确定书手稿计数逐项相同，模板版本已同步到 5；历史 LLM 用量 26 行 / 21,438 token / ¥0.530285，无 `state/longform-report.json`；门禁同样 8/9 通过。
- `h2-reference-20261219-013349.json`：13/13 章、36,640 非空行、564 小节、595 图、185 表；`book_score` 45.0/100（状态为 `no-inventory`：无当前 `source-inventory.json`，覆盖分按不可用计 0；测试污染 5 处）；门禁 9/9 通过；仅作参照读数。

打磨复跑（工具链 v0.10-dev，报告在 `data/tmp/benchmarks/`）：对 boltdb 重新脚手架并确定性分析两次。修复后读数：

- `boltdb-polish-a-20261219-014557.json`、`boltdb-polish-b-20261219-014557.json`：两次独立构建 `metrics` 逐项一致；5/5 章、1,834 非空行（总 2,614 行，叙述 987、代码 483）、124 小节、18 图、37 表（239 表行）、502 源码坐标；叙述占比 53.8%（打磨前 36.2%）；`book_score` 100.0/100（覆盖 40/40、跨章引用 20/20、空壳图 15/15、测试污染 15/15、深度 10/10）；覆盖 100.0%（114/114：2 公开包、26 实质单元、86 公开 API）；门禁 9/9 通过（`longform_rounds` 无报告不参与）；LLM 0 行、0 token、0 费用；总耗时约 1.7s。
- 标题由模板式「`bolt：DB 与 meta 的组件实现`」改为架构主题：「`bolt｜组件实现与模块协作：Bucket 主导的类型群（freelist 协同）`」「`bolt｜组件实现与模块协作：DB 主导的类型群（Stats 协同）`」「`bolt｜组件实现与模块协作：Tx 主导的类型群（pgids 协同）`」「`bolt｜组件实现与模块协作：以 node 为调用枢纽的类型群`」「`cmd/bolt：组件实现与模块协作（PageCommand 主导的类型群）`」。

### 复跑读数对照（boltdb 确定性基线）

| 指标 | 打磨前（`boltdb-fresh-20261219-013349.json`） | 打磨后（`boltdb-polish-a-20261219-014557.json`） |
| --- | --- | --- |
| 非空行 / 总行 | 2,018 / 2,882 | 1,834 / 2,614 |
| 叙述 / 代码 | 731 / 523 | 987 / 483 |
| 叙述占比 | 36.2% | 53.8% |
| 小节 / 图 / 表 / 表行 | 163 / 18 / 82 / 607 | 124 / 18 / 37 / 239 |
| 源码坐标 | 700 | 502 |
| 覆盖 | 81.3%（135/166，31 个 API 缺口） | 100.0%（114/114） |
| `book_score` | 92.5/100 | 100.0/100 |
| 门禁通过 | 8/9（`source_coverage` 退出 1） | 9/9 |
| 确定性分析 LLM 调用 | 受 `ingest_prose` 影响（基准工具临时关闭） | 0 次（确定性入口显式 `--no-llm`） |

## 动作

- 定义成书质量基准协议：对陌生仓库按固定顺序执行 `rebuild` → `analyze-llm`（1-1）/ `replan-chapters`（1-3）→ 长文审稿 → 质量门禁 → `book_score` / `source_coverage` 自动读数 → 人工评分表，记录每步输入、输出、失败项与工具链版本，保证同一快照可重复。已落地为 `core/book_benchmark.py` 的固定步骤：脚手架/重建/模板同步/`analyze` 或 `analyze-llm` → `crossrefs`、`figure_facts`、`diagrams`、`placeholders`、`baselines --check`、`config_schema`、`style_schema`、`book_score`、`source_coverage --json`、读 `state/longform-report.json` → 结构化报告。
- 准备语料快照（只放 `data/tmp/`，不入库）：Go / Java / Python 三种语言各准备中型与大型仓库快照，覆盖单包/多包、不同源码规模与测试占比；boltdb 作为受控实验对象，H2 作为参照基线。放置方式与固定提交口径见 `benchmark-rubric.md` §1.1；语料获取与多语言中/大型实验仍待执行。
- 自动指标与报告收集：采集 `book_score` 分项、`source_coverage` 覆盖缺口、门禁通过/失败项、LLM 调用次数/token/估算费用、各阶段耗时与长文审稿 findings/修复数，输出可对比的结构化报告。已由 `core/book_benchmark.py` 实现，并新增 `test_core_book_benchmark.py` 覆盖指标、退出码、缺失产物、无源码仓与语言探测。
- 迭代打磨：按每轮实验暴露的生成、规划、证据、审稿、门禁缺陷回到工具链修复并补测试，保留改动前后对照读数与失败项清单；重复实验确认质量读数稳定、无退化后再收敛基准。

## 首次受控实验失败项与修复状态

1. **覆盖矩阵 31 个 API 缺正文证据**（已修复）：Go 适配器按语言可见性把 `api`/`api_lines`/`public_methods` 收窄为导出方法（`type` 的未导出辅助方法只计入类型规模，不再进入公开 API 面）；`outline.py` 为每章所选单元或整包生成 `api_surface`（覆盖所有公开生产 API，排除测试单元）；`ingest/api_sections.py` 在确定性章节输出完整公开入口索引，覆盖矩阵与正文证据使用同一公开边界。复跑覆盖 100.0%（2 公开包、26 实质单元、86 公开 API），`source_coverage` 退出 0。
2. **确定性分析受 `[llm].ingest_prose = true` 影响**（已修复）：`core/actions.py` 的 `_chapter_args` 对确定性分析显式传 `--no-llm`、LLM 分析传 `--llm`；`ingest/chapters.py` 新增 `--no-llm` 并在 `ingest/chapter_body.py` 用确定性开关压过 `[llm].ingest_prose` 与 `BOOK_LLM_INGEST`；基准工具保留准备期临时关闭配置键的防线。回归测试覆盖确定性 `analyze` 零 provider 调用、`analyze-llm` 仍启用 provider、两开关互斥。
3. **章节标题偏机械**（已修复）：`ingest/chapter_plan.py` 的确定性标题/简介改用角色主题、单元种类、调用枢纽与规模占比生成架构主题（如「`bolt｜组件实现与模块协作：Bucket 主导的类型群（freelist 协同）`」），多包/整包章改用「`packages`｜…」与关联包数量描述，去掉模板式「X 与 Y 的组件实现」和生硬的「X 等」，并保证标题与 slug 唯一；中/大型仓库的章数与主题切分仍在多语言语料实验中验证。
4. **叙述/表格/图示比例失衡**（已修复）：`chapter_body`/`design_sections`/`api_sections` 把重复的证据表改为证据驱动的要点与段落，补充模块职责、数据模型、子系统协作、关键流程与权衡风险段落，合并逐类小 stub（`### x.y.z` 改为要点），移除重复的知识点表；叙述占比由 36.2% 升到 53.8%，表格由 82 张降到 37 张，小节由 163 降到 124。
5. **长文审稿未覆盖确定性书，LLM 路径缺受控读数**（LLM 路径已补读数；review/high thinking 与确定性书缺口仍在）：新建确定性书按设计没有 `state/longform-report.json`；2026-12-19 boltdb `--generate llm` 真实 provider 受控复跑已完成（见下节），自动后置长文现已触发，但 review/high 在默认 thinking 下仍耗尽 `max_tokens` 无 text，需要请求级禁用 thinking 才完成 6 任务/24 调用/86 findings 的兜底长文。
6. **空壳图基线种子与 `--json` 约定不一致**（已修复）：`audit/placeholders.py` 在基线为空（脚手架种子）且带 `--json` 时仍输出合法 JSON（`recorded: null`、`baseline_recorded: false`、`over: []`、`shrunk: []`）；基准工具把 `--json` 门禁解析失败记为可见失败并保留 `payload_error`。

## 多语言语料确定性基线

语料快照放在 `data/tmp/bench-corpora/<语言>/<仓库>-<提交>/`（`git clone --depth 1` 浅克隆并保留 `.git` 供只读活性信号，不入库；源码行数按该语言后缀统计、含测试）：

另有本地只读真实验证树 `data/tmp/c`（C，plan-12）、`data/tmp/python`（retype，plan-89）与 `data/tmp/rust`（toydb，plan-90），不使用 `bench-corpora/` 子目录约定；来源、提交、文件/行数与读数见下文对应小节，均不入库。

| 档位 | 语言 | 快照 | 提交 | 许可 | 文件 / 源码行 | 测试占比 |
| --- | --- | --- | --- | --- | --- | --- |
| 中型 | Go | caddy | `23ef0d17ecbf79da414e48e2918886d4d1356d34` | Apache-2.0 | 429 / 139,843 | 44.5% |
| 大型 | Go | prometheus | `032e10b20723050d460ef9c273c4321e5af207b5` | Apache-2.0 | 787 / 433,382 | 57.9% |
| 中型 | Java | gson | `e44a74aa314719656369f5f6773fe0d358f8a8cd` | Apache-2.0 | 271 / 60,211 | 61.1% |
| 大型 | Java | commons-lang | `54dd09a3ad7f601d4574ce43f8a2c6c93a531ae9` | Apache-2.0 | 665 / 221,560 | 51.8% |
| 中型 | Python | fastapi | `be154114d8e42cb8700f6da5e674581ee45acca0` | MIT | 1,244 / 137,220 | 73.6% |
| 大型 | Python | django | `75c356457b9c742933124e6dc2eb7422135c5c30` | BSD-3-Clause | 2,943 / 533,906 | 69.5% |

确定性协议（`core/book_benchmark.py --scaffold --generate deterministic`，报告落 `data/tmp/benchmarks/`，工具链 v0.10-dev）：

| 快照 | 报告 | 章 | 非空行 | 叙述 / 代码 | 节 / 图 / 表（表行） | 坐标 | 覆盖 | `book_score` | 门禁 | 耗时 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Go 中型 caddy | `caddy-det-20261219-045932.json` | 12 | 6,110 | 3,509 / 1,196 | 321 / 39 / 112（1,090） | 2,558 | 100.0%（51 包、504 单元、854 API） | 100.0 | 9/9 | 24.65s |
| Go 大型 prometheus | `prometheus-det-20261219-050048.json` | 12 | 9,721 | 6,083 / 1,218 | 390 / 39 / 186（2,036） | 4,720 | 99.8%（124/1,376/2,128，缺 6 单元） | 99.9 | 8/9 | 125.88s |
| Java 中型 gson | `gson-det-20261219-045957.json` | 12 | 4,530 | 2,526 / 972 | 290 / 32 / 84（721） | 1,502 | 97.7%（22/101/488，缺 14 单元） | 95.3 | 8/9 | 8.20s |
| Java 大型 commons-lang | `commons-lang-det-20261219-050048.json` | 12 | 6,210 | 3,695 / 1,219 | 295 / 39 / 90（986） | 3,000 | 97.0%（23/229/1,489，缺 52 单元） | 98.8 | 8/9 | 39.03s |
| Python 中型 fastapi | `fastapi-det-20261219-045957.json` | 12 | 5,886 | 3,343 / 858 | 371 / 26 / 162（1,291） | 1,212 | 99.8%（112/688/92，缺 1 包 1 单元） | 84.9 | 8/9 | 27.78s |
| Python 大型 django | `django-det-20261219-050048.json` | 12 | 14,447 | 9,803 / 1,339 | 474 / 38 / 270（2,822） | 7,070 | 门禁超时（120s） | 门禁超时 | 7/9 | 254.30s |

修复 Python 摘录注释头后 fastapi 复跑 `fastapi-fix-20261219-050427.json`：手稿读数逐项相同（84.9 / 99.8% / 8/9），22 处 Python 摘录头均为 `# file.py:起-止`，无 `//` 头。

### C 小语料真实树验证（plan-12 联动）

验证对象不在 `bench-corpora/<中/大型>` 协议表内，而是用户指定的真实 C 仓库本地快照（只读输入，**未入库**）：

| 项 | 值 |
| --- | --- |
| 路径 | `data/tmp/c`（git 仓库，工作区脏：14 项改动/未跟踪，含 `source/binlogParseGlib.c`、`source/network/network.c` 修改与 `CLAUDE.md`、`docs-stm/`、`src-read.md` 未跟踪） |
| 提交 | `b128c0faaf1a657d09238b7cda1c2a80ad599909`（2020-11-05 20:33:31 +08:00） |
| 规模 | 3 个 `.c` 文件、0 个 `.h`；`wc -l` 3,148 行（2,861 + 0 + 287），分析器按 `换行+1` 计 3,151 行；目录 3 包（`source`、`source.network`、`source.mysqlHelper`，最后一个文件 0 字节） |
| 许可 | 未在快照内核对；仅作本地临时验证输入，不入库、不写入配置或工具链代码 |

基线（工具链 v0.10-dev，修复前，`c-det-20261219-053827.json`）：`book_benchmark.py --scaffold --source data/tmp/c --slug c-det --language c --generate deterministic` 退出 0，报告 3/3 章、584 非空行（叙述 391 / 代码 98）、59 小节、7 图、8 表（33 表行）、18 坐标；覆盖 100.0%（3 包 / 0 单元 / 0 API）、`book_score` 100.0、门禁 9/9、耗时 0.79s。读数虽绿但暴露适配器缺口：清单只有 15 个类型单元且全部 `public=False`，91 + 10 个顶层函数定义（含 static）完全不在 inventory；每个单元 `lines` 取整文件行数（2,862），拆分章把 15 个单元相加成 42,930 行；文件摘要取任意首个块注释，把枚举值注释「Last event of a statement」和宏行内注释「Timeout on read」当成包职责；章节 §1.3.3.1 回退把 8 个私有单元标成「公开的实质单元」。

修复后复跑（`c-det2-20261219-054130.json`、`c-det3-20261219-054130.json`，两次独立脚手架）：`metrics` 逐项一致；3/3 章、878 非空行（叙述 628 / 代码 155）、62 小节、7 图、8 表（38 表行）、273 坐标（`audit/source_refs.py` 按 `BOOK_ROOT` 核验 269/269 有效）；覆盖 100.0%（3 包 / 98 单元 / 98 API，缺口 0）、`book_score` 100.0、门禁 9/9、总耗时 0.93s / 0.90s；章标题变为 `source｜组件实现与模块协作：getMetadataLength 牵头、calcFieldSize 协作的函数群` 与 `source.network：组件实现与模块协作（io_wait 主导的函数群）`；`source` 章行数从 42,930 降为 2,513（所选单元声明跨度之和），`source.network` 包摘要改为空串；`make.py build` 后 `audit/structure.py --gate-level p0` 32/32 通过。

同次改动对既有语料的边界回归（`fastapi-cfix.json`）：FastAPI 中型确定性快照 10 章 / 3,283 非空行 / 覆盖 100.0%（7 包、190 单元、175 API）/ `book_score` 100.0 / 门禁 9/9，`metrics` 与 `fastapi-r2-20261219-052409.json` 逐项一致。

C 适配器修复（`ingest/languages/c.py` + `ingest/api_sections.py`，黄金锁 `c-inventory.json` 同改动重记）：

1. 类型/typedef/原型单元行数改为声明跨度（struct/enum/union 至配对花括号、typedef/原型至顶层 `;`），不再重复整文件行数。
2. 顶层函数定义成为 `function` 单元：`.c` 中非 `static` 定义按外部链接计公开并带自 API/行号，`static` 辅助函数为私有单元且不进 API；头文件原型与 `.c` 定义同名时由头文件原型单元独占（不因扫描顺序重复）。
3. 文件摘要只认首个代码前的首部注释，不再把体内注释当包职责。
4. 章节实质单元索引的旧提纲回退不再把显式 `public=false` 的单元列成公开单元。

仍开放缺口：C `calls` 仍为空（归 plan-91 语言无关调用模型）；同一文件内 101 个单元因共享文件聚类只落在 1 章（本树 2,862 行单章可读，大单文件仓会过大）；0 字节 `.c` 文件生成的空包仍占一整章且有「—」占位句；私有类型被 90 个公开函数挤出核心类型前 6 后不在正文单列；本树没有 `.h`，头文件原型路径仅由夹具覆盖；预处理条件与宏生成声明不解析（沿用设计非目标）。

### boltdb LLM 受控实验

`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug boltdb-llm --generate llm`：

- 生成报告 `data/tmp/benchmarks/boltdb-llm-20261219-045906.json`：5/5 章、1,867 非空行（总 2,680 行；叙述 1,015、代码 483）、129 小节、18 图、37 表（239 表行）、520 源码坐标；`book_score` 100.0/100，覆盖 100.0%（2 公开包、26 单元、86 API），门禁 9/9，总耗时 449.84s（准备 448.83s、门禁 0.97s）；LLM 55 行 / 122,460 token（入 41,791 / 出 80,669）/ ¥2.587716（CNY），模型 `deepseek-v4-flash`，场景 `chapter-draft` 50、`summary` 5；实际记账 provider 全为 `deepseek-main`（默认路由 `opencode-go` 未见成功调用）。
- 草稿账本：`architecture` 0/5 接受、`flows` 0/5、`tradeoffs` 0/5（每章均因 `carries none of the facts' symbols or source coordinates` 拒收，正文回退确定性文案）；`lead` 5/5、`summary` 5/5、`section` 28/29 接受（1 次 `numbers absent from the facts: 64`）。
- 长文审稿：`--generate llm` 的自动后置审稿在新脚手架上被跳过（`chapter_plan` 重写 `book.toml` 为 5 章，但进程内 `Config` 仍缓存脚手架占位单章，`post_generation_files()` 为空）；独立 `longform-review` 首次运行在 review 场景失败：`_complete_anthropic` 未透传 thinking 开关，`deepseek-v4-flash` 把 `max_tokens=8000`（重试 16000 同样）全用于 thinking 块且 `stop_reason=max_tokens`、无 text，动作退出 1，失败响应也未写入 `llm-usage.jsonl`。实验中仅对该请求禁用 thinking（`thinking: {"type":"disabled"}`，不改工具链）后 `bounded_review(rounds=1)` 写出 `state/longform-report.json`：6 任务 / 24 次调用（6 草稿 + 18 审稿，修复调用 0，接受草稿 6、拒绝 0）/ 120 findings（technical 50、reader 46、structure 24；flows 72、architecture 48）/ 0 errors / 0 dropped / 0 duplicates；长文增量 24 行 / 48,686 token / ¥0.839618。
- 合并报告 `data/tmp/benchmarks/boltdb-llm-longform-20261219-051213.json`：5/5 章、1,867 非空行、129 小节、18 图、37 表、520 坐标；`book_score` 100.0、覆盖 100.0%，门禁 10/10 通过（`longform_rounds` 通过，gaps 记录 `longform: 120 findings, 0 errors`）；累计 LLM 82 行 / 173,868 token / ¥3.496225（生成 55 + 失败重试/探针 3 + 长文 24），测量耗时 1.02s。

### boltdb LLM 受控复跑（真实 provider，v0.10-dev）

2026-12-19 在临时脚手架书 `books/boltdb-llm-r2` 复跑（源树同 `boltdb__bolt`，跑完即删；活动 boltdb 书未改，`books/.active` 保持 `h2-source-code-analysis`），时间 2026-12-19 05:47–05:58（北京时间）。声明上限：单次 ≤¥8、准备阶段 ≤900s；实际首跑 420.58s、兜底长文 122.3s（合计约 9 分钟），全部 usage 行合计 ¥3.395461（成功响应 ¥2.792700）。命令：

`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug boltdb-llm-r2 --generate llm`

报告均在 `data/tmp/benchmarks/`：

- 生成报告 `boltdb-llm-r2-20261219-055439.json`：5/5 章、1,868 非空行（总 2,656；叙述 1,011、代码 483）、134 小节、18 图、37 表（239 表行）、617 坐标；覆盖 100.0%（2 包/26 单元/90 API）、`book_score` 100.0、门禁 9/9（`longform_rounds` 无报告不计）；原始 LLM 112 行 / 125,880 token / ¥2.598387（成功 55 行 / 81,290 token / ¥2.110205；失败 57 行 / 44,590 token 估算 / ¥0.488182）。
- 合并报告 `boltdb-llm-r2-combined.json`（在临时书补齐长文报告后 `--book` 复测，protocol.mode=none）：手稿读数同上；门禁 10/10（`longform_rounds` 通过，gaps `longform: 86 findings, 0 errors`）；累计 160 行 / 179,344 token / ¥3.395461。长文原始报告 `boltdb-llm-r2-longform-report.json`。
- 确定性基线 `boltdb-det-r2.json`：5 章 / 1,880 非空行（叙述 1,028、代码 483）/ 129 小节 / 18 图 / 37 表 / 524 坐标，覆盖 100.0%、`book_score` 100.0、门禁 9/9、耗时 1.18s、LLM 0。

前后对照：

| 指标 | 修复前 LLM（`boltdb-llm-20261219-045906.json`） | 修复后 LLM（2026-12-19） | 确定性基线（`boltdb-det-r2.json`） |
| --- | --- | --- | --- |
| 章节 | 5 | 5 | 5 |
| 非空行（叙述/代码） | 1,867（1,015/483） | 1,868（1,011/483） | 1,880（1,028/483） |
| 小节 / 图 / 表 | 129 / 18 / 37 | 134 / 18 / 37 | 129 / 18 / 37 |
| 源码坐标 | 520 | 617 | 524 |
| 覆盖（包/单元/API） | 100.0%（2/26/86） | 100.0%（2/26/90） | 100.0%（2/26/90） |
| `book_score` | 100.0 | 100.0 | 100.0 |
| 门禁 | 9/9 | 首跑 9/9（无长文）；补齐后 10/10 | 9/9 |
| LLM 原始行 / token / 费用 | 55 / 122,460 / ¥2.5877 | 首跑 112 / 125,880 / ¥2.5984；合并 160 / 179,344 / ¥3.3955（成功响应 ¥2.7927） | 0 / 0 / ¥0 |
| 草稿接受（architecture/flows/tradeoffs/section/lead/summary） | 0/5、0/5、0/5、28/29、5/5、5/5 | 6/6、5/5、5/5、28/28、5/5、5/5 | 确定性 |
| 长文 | 自动跳过；独立 6 任务/24 调用/120 findings/0 errors | 自动触发但首轮 review 失败；请求级禁用 thinking 兜底 6 任务/24 调用/86 findings（reader 35、technical 32、structure 19）/0 errors/0 repairs | — |
| 耗时 | 449.84s | 首跑 420.58s + 兜底长文 122.3s | 1.18s |

修复结论：

- **LLM 拒收（已解决）**：生成账本 54/54 草稿接受（architecture 6/6、flows 5/5、tradeoffs 5/5、section 28/28、lead 5/5、summary 5/5），修复前 15 次 `carries none of the facts' symbols or source coordinates` 与 1 次 `numbers absent from the facts: 64` 拒收全部消失。
- **Config 刷新 / 自动长文（已解决）**：`analyze-llm` 在 `chapter_plan` 重写 `book.toml` 后刷新进程内配置，自动进入 `after_ingest` 长文路径并实际发出草稿与 review 调用（修复前直接跳过）；review 失败后动作仍以 0 退出并保留已写正文。
- **thinking 透传（部分解决，review/high 仍失败）**：真实 provider 上 chapter-draft（medium，budget 2048）与 summary（max_tokens 800 降级为 disabled）正常返回文本；review high（max_tokens 8000、budget 4096）首轮仍把 8,000 output tokens 全部耗尽（`stop_reason=max_tokens`、无 text），说明该 provider 的 thinking 预算未给回答留出空间。仅对本次兜底长文请求级禁用 thinking（`_anthropic_thinking` 返回 `{"type":"disabled"}`，不改配置与工具链）后 24 次调用成功。
- **usage / 失败记账（已记录，但引入新偏差）**：失败响应现在写入 `llm-usage.jsonl` 并标 `ok=false/error`，首轮 review 失败消耗的 8,000 token 有记录；但默认路由 `opencode-go` 每次返回缺 `x-opencode-session` 的 `MissingSessionID` 错误包，`_record_failed_response` 对无 usage 的错误包按提示词估算 token 并计费，首跑 112 行中 56 行、合并 160 行中 80 行为 `opencode-go` 估算失败行，抬高报告行数/费用（成功口径为首跑 ¥2.110205、合并 ¥2.792700）。
- **新缺陷 / 剩余缺口**：① `opencode-go` 默认路由必失败并回退 `deepseek-main`，错误包应不按估算 token 记账；② review/high 的 thinking 预算在真实 provider 未生效；③ 内容/适配器观察（非 2026-12-19 验证改动引入）：类型层证据锚点取首个 API 行而非类型声明行（`Bucket` bucket.go:103 vs 声明 36、`DB` db.go:660 vs 45、`Tx` tx.go:100 vs 24、`BucketStats` 753 vs 730），依赖图把同包测试 `testing` 计入生产外部依赖且未记录 `cmd/bolt → bolt` 包间依赖，长文 86 findings 与 112 处重复句/64 个超 400 字符长段显示相邻 1.10–1.12 主题重复、可读性待打磨。

### boltdb 内部 rubric 自评（非双盲）

按 `docs/managements/benchmark-rubric.md` 对 `boltdb-llm-r2` 生成书做单评审者内部自评（证据取自报告、`audit/source_refs.py --json` 与逐章抽读）；**人工双盲评分仍待补**，本表不替代 rubric §1 的独立双盲流程：

| 维度 | 权重 | 内部自评(0–5) | 加权分 | 证据与缺口 |
| --- | --- | --- | --- | --- |
| 架构准确性与系统地图 | 20 | 4 | 16 | 5 章按类型群组织，含模块版图与全书架构总览；扣分：依赖图漏 `cmd/bolt → bolt` 且 `testing` 计入生产外部依赖。 |
| 组件、数据模型、流程与经典设计覆盖 | 20 | 4 | 16 | 覆盖 100%（2 包/26 单元/90 API）、单元索引、不变量/失败路径/流程/权衡；扣分：代表性调用路径多为 1 跳、部分类型无调用边。 |
| 图示与表格解释力 | 15 | 4 | 12 | 18 幅 ASCII 图含真实名称、行数、坐标与箭头，37 张表；扣分：部分图“未记录到包间依赖/调用边”、图注偏模板、证据表在相邻节重复。 |
| 引用可追溯性 | 15 | 4 | 12 | `source_refs` 575/575 引用有效（0 offset/missing/symbol_new），617 坐标；扣分：类型锚点指向首个 API 而非类型声明（如 `DB` db.go:660 vs 45）。 |
| 深度与篇幅均衡 | 10 | 4 | 8 | 5 章 341–448 非空行/章（均值 373.6，目标 150），叙述 1,011/代码 483；扣分：相邻节复述同一批事实拉长篇幅。 |
| 可读性与叙事 | 10 | 3 | 6 | 有导读、阅读路径、小结与练习；扣分：64 个超 400 字符长段、112 处重复句、1.10–1.12 主题重复、`## 1.3.1` 与 `## 1.3` 同级编号不齐。 |
| 样板与占位率 | 5 | 4 | 4 | 空壳图 0、占位符 0、`figure_facts` 通过；扣分：练习提示与“本节围绕…”等模板句重复。 |
| 成本与耗时 | 5 | 4 | 4 | 成功响应 ¥2.7927（原始 ¥3.3955）、首跑 420.6s + 长文 122.3s，在预算内；扣分：默认路由失败与估算失败记账虚高成本读数。 |
| **合计** | **100** | — | **78** | 自动门槛全过（覆盖 100%、`book_score` 100、门禁 10/10、坐标 575/575）；内部自评 78/100 低于人工阈值 80，主因可读性 3 分与图示/引用/依赖图细节；**人工双盲评分待补**。 |

### 近期打磨（provider/thinking/锚点/依赖图/去重，2026-12-19）

工具链修复：

1. **Provider 会话头、默认路由与失败记账**：`data/config/llm_provider.json` 默认路由改为 `deepseek-main`（`supports_thinking: false`），`opencode-go` 保留为备用并在 provider 条目声明 `headers: {"x-opencode-session": "{session_id}"}`；`lib/_llm.py` 的 `_provider_headers` 展开 `{session_id}`/`{provider}` 占位符并在 Anthropic/OpenAI-compatible 两条请求路径都注入；`_record_failed_response` 对没有 `usage` 块的错误包写 `ok:false`/`billed:false` 的零 token/零费用行（`today_cost` 与 token/费用合计不变），带 `usage` 的真实失败仍按 provider 报告值记账；错误包消息带上 provider error 的 type/message。真实端点探测：无 session 头为 400 `MissingSessionID`，带进程级 `x-opencode-session` 已通过头部校验（本机该 key 月额度耗尽返回 429 `GoUsageLimitError`）；`review` 场景改走 `deepseek-main` 后 `thinking=high` 正常返回正文（`[]`，11+1 token，¥0.0001065），不再需要手动请求补丁。
2. **Thinking 高预算健壮性**：provider 声明 `supports_thinking: false` 时请求直接以 `thinking={"type":"disabled"}` 发出（短输出仍按预算降级）；若真实响应 `stop_reason=max_tokens` 且无正文（thinking-only），记录当次真实 usage 后自动以 disabled 重试一次并把 `(provider, model)` 记入进程级不支持集合，后续调用不再烧思考 token；请求契约由 `test_llm_offline.py` 覆盖（会话头展开、错误包零费用、supports_thinking、thinking-only 重试与记忆）。
3. **类型声明行锚点**：`ingest/languages/_base.Unit` 新增 `line` 字段并由 Go/Java/Kotlin/Rust/Python/C 适配器写入声明行（全部黄金锁同改动重记）；`outline` 的 `key_classes`/`overview` 单元保留该字段，`source_model.evidence_for_unit`、架构要点 `_unit_anchor` 与 `unit_surface` 优先取声明行；boltdb 锚点由 `Bucket bucket.go:103 / DB db.go:660 / Tx tx.go:100 / BucketStats bucket.go:753` 改为 `bucket.go:36 / db.go:45 / tx.go:24 / bucket.go:730`，API 行仍保留在 `anchors` 供引用。
4. **Go/项目依赖图**：Go 适配器不把 `_test.go` 文件导入计入生产包 `depends_on`（`testing` 不再进生产外部依赖）；`Module.as_dict` 在前 8 个高频外部依赖之外保留项目内部依赖；`source_model.resolve_dependency` 按包名与声明路径的路径段前后缀匹配把 `github.com/…/bolt` 解析到 `bolt`、`.../cmd/bolt` 到 `cmd/bolt`；`source_model._dependency_edges`、`architecture` 与 `overview` 跳过测试包；boltdb 概览图/依赖表现为 `cmd/bolt ──1──▶ bolt` 且无 `testing`。新增 Go 测试文件导入过滤、内部依赖保留与架构解析单测。
5. **生成散文去重与模板/提示词收口**：新增 `lib/_prose_dedupe.py`（与审计重复句同键的段内/相邻节去重；共享 `seen` 跨章去重；标题/表格/围栏/图注/结构引用块原样保留，含 `第N章`/`详见`/`§N` 或源码坐标的导航与证据句受保护）；`chapter_body.render_chapter` 接入章节级去重，`chapters._emit_all` 在全书生成时共享 `seen`；`_llm_contract.clean_reply` 对 LLM 草稿先做句级去重再截断/契约校验；`api_sections` 把逐类重复的包依赖提示移到小节导语一次，`design_sections` 确定性回退句带上主干单元/示例坐标；语言包与内置提示词、确定性模板增加反重复/不套话约束与章节号以降低跨章样板重复；`longform_rounds._repair_prompt` 要求同时删除与前文重复句与套话。boltdb 确定性重复句键由 33（11.9%）降到 7（1.9%），重复句出现 433→411；fastapi-r3 重复句键 8（1.1%）、django-r3 48（0.8%）。新增 `test_lib_prose_dedupe.py` 覆盖段内/相邻节/跨章、保护句、结构行与 `clean_reply`。

打磨后确定性复跑（报告均在 `data/tmp/benchmarks/`，每次独立脚手架）：

| 快照 | 报告 | 章 | 非空行 | 小节 / 图 / 表 | 覆盖 | `book_score` | 门禁 | 耗时 | 重复句比 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Go 受控 boltdb | `boltdb-r3f-20261219-062649.json` | 5 | 1,850 | 129 / 18 / 37 | 100.0% | 100.0 | 9/9 | 1.20s | 1.9% |
| Python medium fastapi | `fastapi-r3-20261219-061446.json` | 10 | 3,164 | 243 / 22 / 56 | 100.0% | 100.0 | 9/9 | 3.19s | 1.1% |
| Python large django | `django-r3-20261219-061512.json` | 64 | 30,861 | 1,703 / 153 / 537 | 100.0% | 100.0 | 9/9 | 25.98s | 0.8% |

仍开放：双盲人工评分与 LLM 完整两次复跑稳定性对照；未重跑完整 `--generate llm` 受控生成（仅做一次真实 `review` 场景小调用确认 thinking 修复），LLM 书上的重复句/长段实测待下一次真实复跑；opencode-go 端点在本机为外部月额度 429（代码侧 session 头已通，不再作为默认路由）；超大仓章数/体积人工复核；C 调用边（plan-91）与单文件分章/空文件包/私有类型展示。

### 最新验证：provider 路由/字面量清理、真实 provider 复跑与 Python 真实树（2026-12-19）

**provider 路由与配置**：复核发现 `data/config/llm_provider.json` 已加入 `supports_thinking: false` 与备用条目 `headers`，但 `default_provider` 与四个场景路由仍指向 `opencode-go`，与配置手册/changelog 不一致。真实端点 probe：`deepseek-main` 返回正文 `ok`；`opencode-go` 返回外部月额度错误包 `GoUsageLimitError: OpenCode Go usage limit reached (monthly...)`，错误包按零 token/零费用记账（`ok:false`/`billed:false`）。已将默认与场景路由改为 `deepseek-main`（`opencode-go` 保留备用与 `x-opencode-session` 头配置）；测试与手册示例里的 provider 专名改为通用名（`demo`/`primary`/`secondary`/`api.example.invalid`/`LLM <provider>`），手册配置示例仅保留明确指向 `data/config/llm_provider.json` 的仓库默认值说明。

**真实 provider boltdb 复跑**（`boltdb-llm-r4-20261219-084756.json`，`book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug boltdb-llm-r4 --generate llm`，总耗时 240.081s）：

- 5/5 章、1,846 非空行（叙述 984 / 代码 488）、134 小节、18 图、37 表（239 表行）、701 坐标；覆盖 100.0%（2 包/26 单元/90 API）、`book_score` 100.0、门禁 **10/10**（含 `longform_rounds`）。
- 自动长文无需兜底或请求补丁：6 任务 / 24 调用 / 94 findings / 0 errors / 0 rejected drafts / 0 repair calls；生成账本草稿接受 architecture 8/8、flows 8/8、tradeoffs 5/5、section 27/32（5 次事实引用契约拒收后回退确定性文案）、lead 5/5、summary 5/5。
- 用量账本 82 行 / 113,270 token（入 60,573 / 出 52,697）/ ¥1.926663（CNY），全部 `deepseek-main` 成功响应、0 失败行、0 估算失败行；场景 chapter-draft 59、review 18、summary 5；模型 `deepseek-v4-flash`。
- 手稿读数：`book_quality` 重复句 6（0.7%）、超长行 44（>160 字）；类型锚点 `Bucket bucket.go:36`、`DB db.go:45`、`Tx tx.go:24`、`BucketStats bucket.go:730`、依赖图 `cmd/bolt ──1──▶ bolt`、手稿 0 处 `testing` 均确认。

**确定性回归 r6**（报告均在 `data/tmp/benchmarks/`；全部覆盖 100%、门禁 9/9、LLM 0）：

| 快照 | 报告 | 章 | 非空行 | 小节 / 图 / 表 | 坐标 | `book_score` | 耗时 | 重复句比 | 相对前一轮变化 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Go boltdb | `boltdb-r6-20261219-085532.json` | 5 | 1,850 | 129 / 18 / 37 | 562 | 100.0 | 1.24s | 1.9% | 与 r3f/r4 逐项一致 |
| C `data/tmp/c` | `c-r6-20261219-085533.json` | 3 | 865 | 62 / 7 / 8 | 277 | 100.0 | 0.90s | 2.6% | 相对 c-det3（878 行/273 坐标）散文去重后少 13 行、坐标 +4 |
| Python medium fastapi | `fastapi-r6-20261219-085536.json` | 7 | 2,439 | 174 / 16 / 44 | 712 | 100.0 | 3.00s | 0.9% | 相对 r4（10 章/3,164 行）Python 导入依赖与调用接收者修复后变 7 章/2,439 行 |
| Python large django | `django-r6-20261219-085559.json` | 64 | 30,825 | 1,695 / 149 / 527 | 13,242 | 100.0 | 22.90s | 1.0% | 相对 r4 少 36 非空行、4 图、10 表（Python 依赖/调用修复） |
| Go medium caddy | `caddy-r6-20261219-085608.json` | 29 | 10,824 | 734 / 75 / 190 | 3,713 | 100.0 | 8.80s | 1.0% | 与 r4 一致；相对 r2（11,098 行）散文去重后少 274 行 |
| Python 真实树 retype | `python-retype-r6-20261219-085609.json` | 2 | 1,155 | 48 / 5 / 14 | 563 | 96.2 | 1.23s | 0.5% | 新增语料，见下节 |

基准报告新增 `metrics.quality`（`audit/book_quality --json` 的重复句数/比、超长行、行数与 `problems`，不作为门禁，不改门禁 9/9 口径）；同时修复：练习提示不再生成 `主入口`/`相邻工具类型` 假符号、加粗练习行不受跨章共享 `seen` 去重、`resolve_dependency` 排除自身包避免短外部名后缀自匹配、Python 调用只认 PascalCase 接收者（忽略全大写常量）。

### Python 真实源码树（plan-89；`data/tmp/python`，本地只读，未入库）

来源 `git@github.com:yatwql/ImageProcessing.git`、提交 `1dee748b575f1955af6cf3c0db44001794b1237e`（2026-11-20）、MIT、工作区脏 7 项（仅本地验证输入）；`src/` 下 139 个 `.py`（60 生产/78 测试，`wc -l` 19,870 行，测试占比 50.8%），另含 `.venv` 3,055 个第三方 `.py`、`build/lib` 副本与 `*.egg-info`。

- 修复前 `digest`（329 包/3,311 文件/1,268,556 行）把 `.venv` 与 `build/lib` 计入项目源码（约 24 倍膨胀）；共享 `lib/_sourceclass.is_artifact_dir` 修剪隐藏目录与 `venv/node_modules/vendor/build/dist/target/__pycache__/site-packages/egg-info` 后为 **20 包/139 文件/20,009 行**，无 `unparsed` 包。
- Python 适配器修复：全局项目包映射解析相对/绝对导入到最长项目包（`src.python.*`）并去自依赖；调用接收者仅取 PascalCase（忽略 `KEYMAP.get` 等常量）；黄金锁 `python-inventory.json` 同改动重记；既有 `line` 声明锚点、failures/invariants/calls 覆盖保持。
- 读数：7 生产包 / 231 单元 / 249 API，覆盖 100.0%，门禁 9/9，`book_score` **96.2**（唯一扣分：`src.__init__` 摘要提到 `src.test` 被测试污染判据记为 1 处）、563 坐标（`source_refs` 561/561 有效）、2 章/1,155 非空行/48 小节/5 图/14 表、重复句比 0.5%、`book_quality` 超长行 10。
- 仍开缺口：2 章（6 个互依生产包成 1 章 1,028 行 + 0 单元 `src` 包装包单独成 1 章 127 行）；`src.test` 摘要提及的污染误报；`src.python.tools` 暂留在生产面；Python 调用提取只覆盖 PascalCase 跨类调用（真实树 75 条可证路径主要是 `Image.*` 外部断链，项目内调用链归 plan-91）。
- 台账更正：**`plan-88` 是 Kotlin 语言真实源码树验收，本次未提升其状态；Python 对应 `plan-89`（已完成）**。

### Rust 真实源码树（plan-90；`data/tmp/rust`，本地只读，未入库）

来源 toydb、提交 `386153f5c00cb1a88b1ac8489ae132674d96f68a`、Apache-2.0、工作区脏；排除 `target/` 后 49 个 `.rs` 文件、`wc -l` 15,501 行（分析器按换行+1 计 49 文件 / 15,550 行），12 个目录包（11 生产包 + `tests` 测试包），170 个单元（38 enum/59 struct/14 type/11 const/11 trait/36 function/1 static，其中测试包 8 单元）。

- 适配器修复：顶层 `fn` 成为 `function` 单元，逐项声明跨度与 API/行号；类型 API 只取固有 `impl` 公开方法与 trait 目录方法，不再把同文件全部 `pub fn` 共享给每个单元或重复整文件行数；只在花括号深度 0 识别项，`impl` 关联 `type`/函数内 `static` 不成幽灵单元，`struct`/`enum`/`trait`/`union`/`type` 与 `const`/`static`/`fn` 分类正确；解析前掩蔽 `#[cfg(test)]` 项，测试 Runner/imports/panics/asserts/calls 不再进入生产清单；`use`/`pub use` 仅从代码解析（分组/多行/`as`），按 crate 模块树与 Cargo 名映射完整路径到目录包、去自依赖并忽略宏/根类型/外部与测试导入；包摘要优先 `mod.rs` 后 `lib.rs`/`main.rs` 并支持 `#![doc]`；嵌套块注释与字符/生命周期字面量边界补齐；重记 `rust-inventory.json` 并补测试。
- 坐标核验：`audit/source_refs.py` 保留引用路径，按路径后缀消歧重复基名（各目录 `mod.rs`），JSON 暴露 `ambiguous` 并与 `missing`/`offset`/符号漂移一并影响退出码；`core/book_benchmark.py` 把 `source_refs` 纳入基准门禁（当前基准报告为 10/10，含无长文报告时不计入的 `longform_rounds`）。
- 验证读数（`data/tmp/benchmarks/rust-toydb-det1.json`、`rust-toydb-det2.json`，两次独立脚手架，`metrics` 逐项一致）：7/7 章（`book.toml` 映射全部 11 个生产包，`tests` 测试包不占章）、2,928 非空行（叙述 1,617/代码 653）、179 小节、22 图、51 表（476 表行）、1,089 坐标（手稿散文 1,033 处 `.rs:` 引用、去重 464）；覆盖 100.0%（11 包/122 公开单元/191 API，缺口 0）；`source_refs` 1,033/1,033 有效（0 ambiguous/missing/offset）；`book_score` 100.0；门禁 10/10；`metrics.quality` 重复句比 0.4%、超长行 66；耗时 1.913s/2.057s，LLM 0 调用；`outline.py` 无异常。
- 仍开缺口：调用提取仅覆盖 `Type::function(` 关联函数形式（实例方法/模块函数归 plan-91）；`src::sql` 等仅含 `mod.rs` 再导出的 0 单元目录包仍作独立包映射并有覆盖；基准门禁未包含需构建产物的 `structure.py`。

## 跨仓库失败项与缺口（按优先级）

1. **P0 测试/示例/脚手架包被当成公开生产包（Java/Python，章规划与污染判据同源）**：`ingest/source_model.py` 的 `is_test_package`（`:20`/`:91`）与 `audit/source_coverage.py:82` 只检查包名最后一段或完整包名，不含包路径。实测 FastAPI 清单 210 包/4,177 单元/138,464 行中仅 7 个 `fastapi*` 包是生产库，203 包（114,398 行，82.6%）来自 `tests.*`/`docs_src.*`/`scripts`；覆盖矩阵仍把 112 个包当公开包（含 `tests.benchmarks`、`tests.memory_benchmarks`、缺失的 `tests.test_modules_same_name_body.app`），12 章里 9 章是 `scripts`/`docs_src.*`，`book_score` 84.9（污染 7 项），`source_coverage` 退出 1。Django 674 包/536,849 行中 415 个 `tests.*` 包（336,505 行，62.7%）计入公开包，首章学习目标直接列出 `tests.schema`、`tests.model_forms`、`tests.gis_tests.gdal_tests` 等；Gson 的 `com.google.gson.functional`（63 个测试单元）、`com.google.gson.common`、`com.google.gson.metrics`（基准模块）与 `test-shrinker/src/main/java/com/example`（整章）也进入公开面，`com.google.gson.jpms_test` 被排除但其子包 `com.google.gson.jpms_test.opened` 泄漏。
2. **P0 大仓库章节挤包与章节主题错配**：所有确定性快照都被 `PACKAGE_CHAPTER_CAP = 12`（`ingest/chapter_plan.py:47`/`:354`）压到 12 章；包映射数：Django 602/12（每章 36–62 包，12/12 章多包）、Prometheus 124/12（最多 15 包，11/12 章多包）、FastAPI 111/12（最多 17 包，9/12 章多包）、Caddy 51/12（最多 12 包，6/12 章多包）。多包章里次要包只进表格与坐标索引：caddy 第 6 章 10 包中 `modules/caddyhttp/reverseproxy/fastcgi` 出现 165 次而 `internal/metrics` 16 次；第 10 章 12 包中 `cmd` 242 次而 `caddytest` 80 次。Django 还出现章主题与标题错配：`ch-7-django-db-migrations-operations.md` 标题为「GDAL 主导的类型群」（该章 62 包中含 `django.contrib.gis.gdal.raster` 与 40 个测试包），`ch-8` 标题主体为 `DatabaseOperations`、`ch-10` 为 `BaseCommand`、`ch-11` 为 `SessionBase`，都与章名包不符。
3. **P0 单元覆盖缺口与 Java 接口 API 漏计**：4 个完成的确定性子集都出现 `source_coverage` 退出 1 而 `book_score` 仍 ≥95：commons-lang 缺 52/229 单元（API 1,489/1,489 全覆盖）、gson 缺 14/101 单元（API 488/488 全）、prometheus 缺 6/1,376 单元（API 2,128/2,128 全）、fastapi 缺 1 包 1 单元（API 92/92）。gson 缺失单元为 `com.example` 8 类 + `com.google.gson` 5 个接口（`ExclusionStrategy`、`FieldNamingStrategy`、`JsonSerializationContext`、`JsonSerializer`、`ToNumberStrategy`）+ `GsonBuildConfig`；根因是 `chapter_body.py:438` 按 `max_classes_per_package=6` 截断核心类型表，正文没有逐个列出单元名，而 `outline` 的 `api_surface` 覆盖了方法级 API；Java 适配器 `languages/java.py:24` 的 `METHOD_RE` 又要求显式 `public`，接口方法（隐式 public）不进 `api`，使接口单元既无方法行又易缺名称证据。Python 侧 `apis` 仅 92 个（688 单元）是按函数单元跳过自 API 行（`source_coverage.build_matrix`），跨语言 API 计数不可直接比较。
4. **P1 大仓库证据扫描性能与 120s 门禁超时**：Prometheus 125.88s（准备 25.10s、门禁 100.56s）中 `book_score` 68.29s、`source_coverage` 31.86s，其余 7 道门禁合计 <0.4s；commons-lang 39.03s（15.17s+12.47s）、caddy 24.65s（12.76s+5.42s）、fastapi 27.78s（`book_score` 22.45s 而 `source_coverage` 仅 2.23s）。Django 准备 13.34s、门禁 240.65s，`book_score` 与 `source_coverage` 均在 `core/book_benchmark.py:52` 的 `GATE_TIMEOUT_S = 120` 被终止，报告中的 `score`/`coverage` 为 error（findings 记录 `timeout after 120s`），总分与覆盖不可用。根因：`audit/source_coverage.py:298` 的 `_coord_files` 对每个单元/API 线性扫描全部坐标，`_has_token` 对每个符号重编译正则并扫整部手稿，`audit/book_score.py:180-204` 的污染扫描再对每个测试单元扫一遍手稿，且 `book_score._coverage_component`（`:103`）调用 `source_coverage.build_report()` 后基准工具又单独跑一次 `source_coverage.py`，重复计算；Django 覆盖目标为 618 包/2,878 单元/4,495 API、手稿 1.4MB/14,447 非空行。
5. **P1 LLM 长文 prose 系统性拒收与契约/截断风险**：boltdb 受控实验中 `architecture`/`flows`/`tradeoffs` 每章 0/5 接受（15 次拒收），问题均为 `carries none of the facts' symbols or source coordinates`；`section` 1/29 因 `numbers absent from the facts: 64` 拒收。模型完成 token 650–2,600 却无任何 facts 引用留在最终文本；`ingest/chapter_body.py:110-152` 的 `prose()` 先剥离围栏/标题并按契约 `max_chars` 截断再交给 `_llm_contract.enforce`，尾部引用会被截掉；提示词要求「至少引用一个符号或源码坐标」但 facts 引用多为 `Bucket.Bucket` 这类限定名，需核对截断顺序、引用候选与提示词约束后重跑。
6. **P1 长文审稿后置链路、Anthropic thinking 透传与失败计费缺陷**：(a) 新脚手架 `analyze-llm` 进程中 `chapter_plan` 重写 `book.toml` 后 `Config` 未刷新，`ingest_report.post_generation_files()` 只看到旧占位单章并返回空，自动后置审稿提示「跳过（没有可审的章节文件）」；(b) `lib/_llm.py` 的 `_complete_anthropic` 未把 `params["thinking"]` 传给请求，`review` 场景 `thinking=high` + `max_tokens=8000` 被 deepseek-v4-flash 全部消耗在 thinking 块（`stop_reason=max_tokens`、`content` 无 text），抛出 `provider returned no text` 导致审稿动作退出 1（提升到 16000 仍复现）；(c) 失败响应在 `_record` 之前抛出，8000/16000 输出 token 未记入 `llm-usage.jsonl`，用量与费用被低估；本实验用 `thinking: {"type":"disabled"}` 的临时请求补丁完成 6 任务/120 findings 的有界审稿。

## P0/P1 修复与复跑读数

工具链修复：

1. **路径感知的生产/辅助包判定**：新增 `lib/_sourceclass.py`，按包名与声明路径的目录段识别 `tests/test/__tests__/spec/testdata/examples/examples_*/docs_src/docs/benchmarks/benchmark/fixtures/fixture/demo/demos/samples/scripts` 及 `test_*`/`test-*`/`*_test` 段；`source_model`、`chapter_plan`、`outline`、`source_coverage` 统一调用它，包节点保留 `path`，覆盖矩阵与章节规划不再把 FastAPI `tests.*`/`docs_src.*`/`scripts`、Django `tests.*`、Gson `src/test`/`test-shrinker`/`jpms_test.*` 等辅助包算作公开生产面。
2. **大仓库章规划**：`PACKAGE_CHAPTER_CAP` 12→64，`package_chapter_budget` 按包数（每 6 包一章）与实质单元数（每 24 单元一章）取大并封顶；多包章按包重要度排序后以首个主导包取标题/简介单元，修复章节名与标题主导单元错配；小仓库仍保持既定行为，新增 200/600 包合成测试与路径过滤测试。
3. **单元/API 证据完整性**：`outline` 新增 `unit_surface`（全部公开生产实质单元），`api_sections` 输出 §3.3.1 实质单元索引；`chapter_body` 保留核心类型表可读上限而由单元索引覆盖全部单元；Java 适配器补接口隐式公开方法（含 default 方法、排除 private）；`source_coverage` 不再跳过 Python 函数自 API，API 计数与矩阵口径统一。
4. **证据扫描与门禁性能**：`source_coverage` 单次扫描章节坐标并按路径/基名建索引，新增缓存式 `TokenIndex`（纯标识符走词表、带点/斜线选择器走边界 `find`）；`book_score` 复用 `TokenIndex` 并先查包名再查测试单元；无测试树的封面事实按 0 测量并保持缺失 test_root 未解析语义。
5. **LLM 契约与长文链路**：`_llm_contract` 将提示词里 `、` 连接的 `symbols/anchors` 拆成单条引用检查，新增 `clean_reply` 在截断时保留尾部的唯一事实引用；`chapter_body.prose` 与 `longform_rounds._clean_reply` 共用它；`ingest_report.after_ingest` 在 `chapter_plan` 改写 `book.toml` 后刷新进程内 `Config`；`_complete_anthropic` 透传 `thinking` 开关与预算（`off` 禁用、等级转有界预算、短输出预算降级为禁用），失败响应（含无 text）也把 usage 写进 `llm-usage.jsonl` 并标 `ok=false`/`error`；`_record` 修正目录 ensure，失败记账不遮蔽 provider 错误。
6. **工具链门禁**：新增 `core/llm_session.py` 转发会话用量助手，`app/cli|tui|web` 经 `core` 导入满足 `llm_policy`；`docs/managements/benchmark-rubric.md` 补软件/版本头，活动 boltdb 书按无 `test_root` 规则重算封面事实与合并稿；重记活动书的 `function-length` 基线与行数台账，配置手册覆盖率阈值与当前配置对齐，`scripts/check.sh p0`（lint + 快门禁 + 全量 tests）通过。

确定性语料复跑（`core/book_benchmark.py --scaffold --generate deterministic`，报告在 `data/tmp/benchmarks/`）：

| 快照 | 报告 | 章 | 非空行 | 覆盖（包/单元/API） | `book_score` | 门禁 | 耗时（门禁；`book_score`/`source_coverage`） | 复跑前读数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Go 中型 caddy | `caddy-r2-20261219-052551.json` | 29 | 11,098 | 100.0%（51/504/1,009） | 100.0 | 9/9 | 8.13s（1.23s；0.58s/0.30s） | 12 章 / 6,110 行 / 100.0%（51/504/854）/ 100.0 / 9/9 / 24.65s |
| Go 大型 prometheus | `prometheus-r2-20261219-052635.json` | 64 | 25,615 | 100.0%（117/1,365/2,728） | 100.0 | 9/9 | 33.11s（4.59s；2.77s/1.33s） | 12 章 / 9,721 行 / 99.8%（缺 6 单元）/ 99.9 / 8/9 / 125.88s |
| Java 中型 gson | `gson-r2-20261219-052427.json` | 4 | 2,313 | 100.0%（13/77/461） | 100.0 | 9/9 | 4.14s（0.54s；0.13s/0.12s） | 12 章 / 4,530 行 / 97.7%（缺 14 单元）/ 95.3 / 8/9 / 8.20s |
| Java 大型 commons-lang | `commons-lang-r3-20261219-052804.json` | 11 | 6,349 | 100.0%（18/229/1,659） | 100.0 | 9/9 | 14.53s（1.05s；0.43s/0.30s） | 12 章 / 6,210 行 / 97.0%（缺 52 单元）/ 98.8 / 8/9 / 39.03s |
| Python 中型 fastapi | `fastapi-r2-20261219-052409.json` | 10 | 3,283 | 100.0%（7/190/175） | 100.0 | 9/9 | 2.79s（0.53s；0.16s/0.10s） | 12 章 / 5,886 行 / 99.8%（112/688/92；缺 1 包 1 单元）/ 84.9 / 8/9 / 27.78s |
| Python 大型 django | `django-r3-20261219-052812.json` | 64 | 31,893 | 100.0%（198/2,798/5,433） | 100.0 | 9/9 | 21.99s（8.58s；4.31s/3.77s） | 12 章 / 14,447 行 / 门禁 120s 超时 / 门禁超时 / 7/9 / 254.30s |

复跑结论：六个快照全部门禁 9/9、覆盖 100%、`book_score` 100.0；Django 从 254.30s 降到 21.99s（`book_score`/`source_coverage` 各约 4s，不再触发 120s 超时），Prometheus 从 125.88s 降到 33.11s；生产包数收敛为 FastAPI 7、Gson 13、Django 198、commons-lang 18、caddy 51、Prometheus 117；章标题的主导包/单元与选择器首个包一致；API 计数纳入函数自 API 与 Java 接口方法后更完整。

以上为前序读数与缺口；review/high thinking、opencode-go 会话头与失败记账、类型锚点、Go 依赖图（`testing`/`cmd/bolt → bolt`）与重复句已在近期打磨小节处理。仍开放：双盲人工评分与 LLM 两次复跑稳定性对照未做；Django/Prometheus 大规模书章数增长后尚未做内容体积/章长人工复核；`book_score` 的测试污染判定为避免普通词误报已跳过仅由路径判定且名为通用词的辅助包，需在人工评分中复核测试污染覆盖是否足够；C 真实树缺口见上节（调用边、单文件分章、空文件包、私有类型展示与预处理边界）。

### 打磨后确定性全语料复跑与压力语料（r7，2026-12-19）

按确定性协议（`core/book_benchmark.py --scaffold --source … --generate deterministic`，每语料两次独立脚手架，临时书跑完即删、`books/.active` 保持 `h2-source-code-analysis`）复跑；报告均在 `data/tmp/benchmarks/<slug>-r7-{a,b}.json`，两次 `metrics` 逐项一致（下表为 a 报告读数；`gates` 为通过/参与计数）：

| 语料 | 报告 | 章 | 非空行 | 节/图/表 | 坐标 | 覆盖（包/单元/API） | `book_score` | 门禁 | 耗时 | 平均句长/重复句%/超长行 | 练习·章长·坐标最少/术语 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| boltdb | `boltdb-r7-{a,b}.json` | 5 | 1,850 | 129/18/37 | 562 | 100.0%（2/26/90） | 100.0 | 10/10 | 1.41s | 69.2 / 1.9 / 17 | 4 · 329–458 · 81 / 0 |
| C `data/tmp/c` | `c-r7-{a,b}.json` | 2 | 745 | 45/6/7 | 277 | 100.0%（3/98/98） | 100.0 | 10/10 | 1.16s | 107.2 / 0.6 / 6 | 4 · 253–492 · 54 / 0 |
| Python retype | `python-retype-r7-{a,b}.json` | 2 | 1,155 | 48/5/14 | 563 | 100.0%（7/231/249） | 96.2 | 10/10 | 1.32s | 157.7 / 0.5 / 10 | 4 · 127–1,028 · 0 / 0 |
| Rust toydb | `rust-toydb-r7-{a,b}.json` | 7 | 2,927 | 179/22/51 | 1,089 | 100.0%（11/122/191） | 100.0 | 10/10 | 2.07s | 86.8 / 0.4 / 66 | 4 · 341–503 · 104 / 0 |
| Java gson | `gson-r7-{a,b}.json` | 4 | 2,268 | 108/14/36 | 1,117 | 100.0%（13/77/461） | 100.0 | 10/10 | 4.30s | 181.2 / 1.4 / 134 | 4 · 402–724 · 152 / 0 |
| Java commons-lang | `commons-lang-r7-{a,b}.json` | 11 | 6,221 | 283/36/84 | 3,364 | 100.0%（18/229/1,659） | 100.0 | 10/10 | 18.66s | 215.5 / 0.7 / 424 | 4 · 446–1,046 · 195 / 0 |
| Go caddy | `caddy-r7-{a,b}.json` | 29 | 10,800 | 734/75/190 | 3,709 | 100.0%（51/504/1,009） | 100.0 | 10/10 | 10.07s | 107.2 / 0.8 / 447 | 4 · 284–831 · 44 / 0 |
| Python fastapi | `fastapi-r7-{a,b}.json` | 7 | 2,439 | 174/16/44 | 712 | 100.0%（7/190/175） | 100.0 | 10/10 | 4.33s | 85.9 / 0.9 / 51 | 4 · 188–576 · 7 / 0 |
| Go prometheus | `prometheus-r7-{a,b}.json` | 64 | 24,250 | 1,623/157/412 | 8,224 | 100.0%（117/1,351/2,711） | 100.0 | 10/10 | 37.83s | 106.2 / 0.6 / 730 | 4 · 272–1,548 · 37 / 0 |
| Python django | `django-r7-{a,b}.json` | 64 | 30,824 | 1,695/149/527 | 13,240 | 100.0%（198/2,797/5,432） | 100.0 | 10/10 | 34.16s | 144.1 / 1.0 / 845 | 4 · 290–984 · 63 / 0 |

以上九份 r7 报告均 `metrics` 成对一致、门禁 10/10；`metrics.quality` 新增的分项读数（读数含 `readability`/`terms`/`exercises`/`chapter_length`/`coords` 与逐章 `per_chapter`，`problems` 写入 `gaps`）在全部生成书暴露同一批质量缺口：`glossary.md` 仅为空骨架（术语最少 0）、平均句长普遍超 45、长行与部分章长偏长；这些是报告/gap 读数而非门禁，不改门禁计数。注意：这些 r7 报告生成于最后一批通用修复（Java 测试包拆分、`package_prefix`/可配置门禁超时、`resolve_paths` 索引与断点行上限、章节阅读路径通用化）之前；最后一次不再新增修复后需重跑同协议确认读数漂移。

### 大型压力语料与工具链自身语料（2026-12-19）

- **Rust/Python/C 真实树与 6 语料**已在本文件其他小节与 `plan-89`/`plan-90`/`plan-12` 记录；新登记 `data/tmp/skywalking`（Apache SkyWalking，提交 `768d0693aac34ed49ce4d1c89e4a56df353e4140`，Apache-2.0）与工具链自身 `src/python`（bookwright，提交 `1eaf1ff520de97cb8746df48199483994968ffb0`，工作区脏）到 `benchmark-rubric.md` §1.1 与本地 `data/tmp/bench-corpora/provenance.json`（增加语言/许可/规模字段）。
- **SkyWalking 探测**（`skywalking-probe.json`，最终代码，`--package-prefix org.apache.skywalking`）：原始 4,030 `.java` / 448,769 行，排除 `target`/`build`/`generated` 后 2,608 文件 / 290,832 行（测试路径 447/64,023 行）；清单 605 包（438 生产包 + 167 `.__test__` 测试变体包）、2,580 单元、293,317 分析行；64/64 章、35,400 非空行（叙述 19,829 / 代码 6,140）、1,974 小节、193 图、813 表、16,033 坐标；覆盖 100.0%（438 包/2,058 单元/5,570 API）、`book_score` 100.0、耗时 49.79s（准备 30.86s，门禁 17.27s：`book_score` 8.63s、`source_coverage` 6.93s）；门禁 9/10——`source_refs` 因 `MemberClaim` 缺 `method`/`doc_line` 崩溃（失败因修复前运行），修复后需重跑确认 10/10。`metrics.quality` 读数：平均句长 235.4、超长行 8,846、练习 4/章、章长 332–835、坐标最少 104、术语 0；`gaps` 记录这些质量问题。
- **工具链自身语料**（`toolchain-r7-{a,b}.json`，两份 `metrics` 一致）：`src/python` 258 个 `.py` / 85,452 行（不含 `src/test`、`books/`、`data/tmp/`、`docs/`）；清单 9 包/1,781 单元/1,862 API，覆盖 100.0%；1/1 章、4,334 非空行（叙述 3,950 / 代码 176）、34 小节、6 图、16 表、3,776 坐标；`book_score` 92.0（覆盖 40/40、跨章引用 12/20 因单章 0 引用、空壳图 15/15、污染 15/15、深度 10/10）；门禁 9/10（`crossrefs` 失败：`ch1(0)`）；耗时 3.30s/3.27s；`metrics.quality` 平均句长 1012.4（生成段超长句）、超长行 9、练习 4、章长 4,334、坐标 3,776、术语 0；`package_prefix` 未传为空。暴露缺口：全部生产包为一个连通分量时整库塌缩成单章（4,334 行）且单章无法满足跨章引用最小 2；Python 工具链自身层级包以 `lib`/`core` 等为顶层包名、未带 `src.python` 前缀（源根为 `src/python`），`package_prefix` 需显式传入或由基准通用推导。自审另行记录待修项（此处只登记未改）：`check_architecture.source_names` 取 `src_main` 首段 `src`，对 `src_*` 产生误报/自词汇；`source_model.is_test_unit` 按文件名把 `test_report.py`、`audit/test_redundancy.py` 当测试文件，应要求测试路径段；`Unit.as_dict` 的 `api`/`api_lines` 24 条上限截掉 `Config` 等大类方法；Python 依赖把 `__future__` 计为顶层外部依赖；`source_refs` 的 Python 类/成员声明未验证（只按文件基名索引）。
- 上述通用修复（均带测试）：`lib/_sourceclass.py` 将 `testing` 段与 `_testing`/`-testing` 后缀列为非生产、Java `Test/Tests/IT/Spec.java` 文件名按原大小写识别为测试；Java `package_of(root, path)` 把 `src/test` 等非生产路径的源文件拆入 `<package>.__test__` 变体包，防止测试文件行数/导入污染生产包；`Analyzer.analyze` 一次性构建方法与调用者索引传给 `resolve_paths`，并把每包断点行限制为 16 条；`scaffold.set_package_prefix` 与 `book_benchmark --package-prefix` 记录绑定前缀；`book_benchmark` 门禁超时改为 `[toolchain] step_timeout_s`（可 `--gate-timeout` 覆盖）并在 `protocol.gate_timeout_s`/每门禁 `limit_s` 记录；`source_refs` 增加根相对路径精确匹配（修复 caddy 112 处同名基名歧义）并修复成员声明漂移报告（`MemberClaim.doc_line`/`method`）；`chapter_body` 阅读路径改为通用“包入口说明”；`_sourceclass` 产物目录补 `generated`/`out`。

### r7 质量缺口收口（plan-123，2026-12-19）

按确定性协议（`core/book_benchmark.py --scaffold --source … --generate deterministic`，临时书跑完清理）复跑 boltdb、C `data/tmp/c`、Rust toydb、Python retype、Prometheus、Django、SkyWalking；报告/读数落在 `data/tmp/benchmarks/`（前缀 `plan123-r8-`）。质量读数前后对照（前取上表 r7 报告）：

| 语料 | 平均句长 | 超长行 | 术语最少（前→后） | 质量 `problems` | 章/章长（后） |
| --- | --- | --- | --- | --- | --- |
| boltdb | 69.4 → 32.9 | 17 → 0 | 0 → 6 | 2 → 0 | 5 章，344–470 |
| C | 107.2 → 29.5 | 6 → 0 | 0 → 6 | 2 → 0 | 2 章，266–505 |
| Rust toydb | 86.8 → 32.4 | 66 → 0 | 0 → 6 | 2 → 0 | 7 章，354–523 |
| Python retype | 157.7 → 29.9 | 10 → 0 | 0 → 6 | 4 → 0 | 6 章，321–529（原 2 章 127–1028） |
| Go Prometheus | 106.2 → 33.6 | 730 → 0 | 0 → 6 | 2 → 0 | 64 章，291–855（均 412；原 272–1548 均 379） |
| Python Django | 144.1 → 33.8 | 845 → 0 | 0 → 6 | 2 → 0 | 64 章，314–1010（均 509；原 290–984 均 482） |
| Java SkyWalking | 235.4 → 41.3 | 8846 → 6 | 0 → 6 | 2 → 0 | 64 章，384–892（均 605；原 332–835 均 553） |

实现与决定：

- **术语表**：`ingest/back_glossary.py` 从 outline 包/单元摘要与章节实际文本生成有界条目（每章目标 6 条、总量上限 480/按章数放宽至 1200），带源码摘要与真实章节引用，保留人工条目；`chapters.py` 章节生成后自动执行，脚手架骨架标注自动补全。
- **可读性**：`lib/_prose_format.py` 分句/折行并保护表格、围栏、标题、图注、内联代码、坐标与 `第N章《…》` 标题；`_llm_contract.clean_reply` 与 `_prose_dedupe` 接入；确定性模板缩短句子、截断长摘要与长包清单；`lib/_sentences.py` 让每个列表项独立成句并跳过参考索引行，`_mdutil.reference_only`/`long_line_prose` 统一识别参考行与单个超预算源码路径行。
- **章规划与 64 章复核**：`ingest/chapter_groups.py` 把超过 2 倍均衡份额的依赖分量拆为单包重排、将 ≥4 章书中的薄桶（<40 源行）并入相邻章；Prometheus 的 1548 行异常章收敛为 855 行，Django/SkyWalking 无空/薄章（最小 314/384 行），最大章 1010/892 行；retype 从 2 章（127/1028）变为 6 章（321–529）。决定保留 `PACKAGE_CHAPTER_CAP = 64`（三本 64 章书均无薄章、最大章远低于声明区间，过载根因在未拆依赖分量）；章长增加来自折行与长文标记，三本大书均未超新书声明区间 `[150, 8000]`。
- **长文修复安全应用**：`core/longform_rounds.py --apply`（默认只读）经 `core/longform_apply.py` 只应用通过契约/引用复验的接受/修复文本，按原内容摘要备份到 `tmp/longform-backup/`，写后跑 `source_refs`/`crossrefs` 门禁，失败即回滚并写错误；默认报告仍确定性且 `counts` 形状不变。
- **仍开缺口**：SkyWalking `source_refs` 仍为既有 `MemberClaim.method` 崩溃（r7 已知，非该改动引入；其余门禁 9/10，`book_score` 100、覆盖 100%）；LLM 真实 provider 的长文 `--apply` 端到端复跑未做，仅以 mocked LLM/临时手稿单测覆盖；双盲人工评分待补（两次 LLM 复跑与盲评包已由 plan-119 完成）。

### plan-119 双盲验证与 LLM 两次复跑（2026-12-19）

按 rubric §1.5 用当前工具链对 boltdb 源快照 `books/boltdb-source-code-analysis/srcref/boltdb__bolt`（commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`，只读）执行两次独立完整 `--generate llm` 受控构建（`core/book_benchmark.py --scaffold --source … --language go --generate llm`，两次均经默认路由 `deepseek-main`，无 fallback/请求补丁；临时脚手架书运行后清理）：

| 运行 | 报告 | 章 | 非空行（叙述/代码） | 节/图/表 | 坐标 | 覆盖 | `book_score` | 门禁 | LLM 行/token/费用 | 耗时 | 长文（任务/调用/findings/errors） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | `data/tmp/benchmarks/plan119-llm-a.json` | 5/5 | 2,213（1,390/483） | 134/18/37 | 663 | 100.0% | 100.0 | 11/11 | 79 / 87,953 / ¥1.65234 | 279.72s | 6/24/94/0 |
| B | `data/tmp/benchmarks/plan119-llm-b.json` | 5/5 | 2,235（1,412/483） | 134/18/37 | 657 | 100.0% | 100.0 | 11/11 | 79 / 73,203 / ¥1.519308 | 262.972s | 6/24/79/0 |

两次质量读数：平均句长 32.1/32.3、超长行 2/1、重复句 5 句（0.4%）/5 句（0.4%）、术语最少 6/6、练习 20/20、章长 398–517/409–511、坐标最少 97/92、`book_quality` problems 0/0；自动长文均 6/6 接受、0 rejected/0 repairs/0 errors；生成草稿接受 A/B 均为 71/78（`section` 22/29，7 次契约拒收回退确定性文案，两次一致；其余任务全接受）。报告与原始长文/用量/账本落 `data/tmp/benchmarks/plan119-llm-{a,b}{,-longform,-usage,-ledger}.*`，手稿副本落 `data/tmp/plan119-book-a|b/`。

匿名盲评包已备好：`data/tmp/plan119-blind/`（`README.md`、`scores-template.md`、`packet-a/`、`packet-b/`，只含正文章节与术语表/索引，不含报告/门禁/历史评分/运行标签；A/B 对照只在包外 `data/tmp/plan119-blind-mapping.json`）。仍待两名独立评审者按 `docs/managements/benchmark-rubric.md` 逐维评分并由协调者合并成本维度；双盲阈值与最终判定见 `docs/plan/quality-validation/plan.md`，`plan-119` 保持进行中。

## 后续步骤

- 已补齐：provider 会话头/默认路由、thinking 高预算降级与 thinking-only 自动重试、错误包零费用记账、类型声明行锚点、Go 测试导入过滤与内部依赖解析、生成散文去重；`review` 场景真实小调用已在不手动改请求的前提下返回正文。
- 已完成 plan-119 两次完整 `--generate llm` 受控复跑与盲评（未通过），并由 plan-125 整改后再次完成两次完整 LLM 复跑（`plan125-llm-{a,b}.json`，见文末小节）与新盲评包 `data/tmp/plan125-blind/`；仍待两名独立盲评者对 plan-125 匿名书稿复评，另修 A 长文契约误拒与残留摘要截断。
- 复核 Django/Prometheus 大规模书的章长/内容体积与章数分布，按真实质量读数决定是否为超大仓调整章预算上限或密度；评估 Java/Kotlin/Rust/C/Python 适配器公开 API 可见性与包路径语义的剩余边界。


### plan-125 整改后确定性回归 r9（2026-12-19 北京时间）

按同一确定性协议（`core/book_benchmark.py --scaffold --source … --generate deterministic`，临时书跑完即删）复跑 boltdb、C、Rust、Python retype；报告 `data/tmp/benchmarks/plan125-r9-{boltdb,c,rust,retype}.json`。前后读数（前取 `plan123-r8-*`）：

| 语料 | 报告 | 章 | 非空行（前→后） | 覆盖 / 门禁 | `book_score`（前→后） | 术语最少/总数（前→后） | 平均句长/超长行（后） | 质量 problems |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| boltdb | `plan125-r9-boltdb.json` | 5 | 1,918 → 1,962 | 100% · 10/10 | 100.0 → 100.0 | 6/40 → 25/193 | 37.9 / 0 | 0 |
| C `data/tmp/c` | `plan125-r9-c.json` | 2 | 771 → 1,099 | 100% · 10/10 | 100.0 → 100.0 | 6/14 → 14/108 | 35.5 / 0 | 0 |
| Rust toydb | `plan125-r9-rust.json` | 7 | 3,071 → 3,215 | 100% · 10/10 | 100.0 → 100.0 | 6/63 → 48/456 | 40.1 / 1 | 0 |
| Python retype | `plan125-r9-retype.json` | 6 | 2,385 → 2,628 | 100% · 10/10 | 96.2 → 100.0 | 6/49 → 29/325 | 37.1 / 0 | 0 |

说明：非空行与术语增长来自完整中文术语表、索引引用章节条目与章节专属证据文案；boltdb 同步重生成后 `structure` 51/51、`index` 163 主/92 子/43 参见、`index_xrefs` 0 issues、`source_refs` 586/586；Rust 残余 1 条超长行为源码长路径引用，阈值可解释。真实 provider 两次 LLM 构建已完成（见下节），盲评复评仍待执行。

### plan-125 整改后 LLM 两次复跑与盲评缺陷复核（2026-12-19 北京时间）

按 plan-119 同一命令对 boltdb 源快照执行两次独立完整 `--generate llm` 受控构建（`core/book_benchmark.py --scaffold --source books/boltdb-source-code-analysis/srcref/boltdb__bolt --slug plan125-llm-a|b --language go --generate llm --out data/tmp/benchmarks/plan125-llm-a|b.json`；临时脚手架运行后清理；均经默认路由 `deepseek-main`，0 失败行/无 fallback/无兜底长文）；报告 `data/tmp/benchmarks/plan125-llm-{a,b}.json`、原始 `-{longform.json,usage.jsonl,ledger.jsonl}`，手稿副本 `data/tmp/plan125-book-{a,b}/`，匿名盲评包 `data/tmp/plan125-blind/`（不在包内放映射/评分/报告，映射在 `data/tmp/plan125-blind-mapping.json`）。

| 运行 | 报告 | 章 | 非空行（叙述/代码） | 节/图/表 | 坐标 | 覆盖 | `book_score` | 门禁 | LLM 行/token/费用 | 耗时 | 长文（任务/调用/findings/errors） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | `plan125-llm-a.json` | 5/5 | 2,037（1,177/527） | 129/18/39 | 678 | 100.0%（2/26/90） | 100.0 | 10/11（`longform_rounds` 失败） | 72 / 78,002 / ¥1.108679 | 145.896s | 6/21/48/1（accepted 5、rejected 1） |
| B | `plan125-llm-b.json` | 5/5 | 2,054（1,194/527） | 129/18/39 | 700 | 100.0%（2/26/90） | 100.0 | 11/11 | 75 / 51,206 / ¥0.982349 | 151.516s | 6/24/69/0（accepted 6） |

与 plan-119 A/B（2,213/2,235 非空行、134 小节/18 图/37 表、663/657 坐标、术语最少/总 6/36、句长 32.1/32.3、重复句 0.4%、两次均 11/11 门禁）对照：`book_score` 100 与覆盖 100% 保持；小节由 134 降到 129，图表 39、坐标 678/700、术语最少/总 28/199 与 25/202 明显充实；平均句长 39.2/39.8、重复句 1.3%/1.1% 略升；`source_refs` 636/636 与 658/658 全有效。生成草稿接受 A 57/71（生成 42/56，section 16/25）、B 64/74（生成 46/56，section 17/25），高于 plan-119 的拒收次数来自新契约对真实标识符的误拒（见下）。

盲评缺陷复核（A/B 均可见）：包/文件行数统一为 24 生产文件/6,305 行（`bolt` 23/4,564、`cmd/bolt` 1/1,741；旧错值 656/837/774/932/4,953 与 26 文件 0 处）；正文 0 处 `testing`/`_test.go`/`main_test`，`book_score` 污染项 15/15；依赖方向一致（`bolt` 基础层被 `cmd/bolt` 依赖 1 处，`cmd/bolt` 入口层依赖 `bolt`）；方法锚点可核（如 `DB.Begin` db.go:459、`DB.Update` db.go:581、`BenchResults.ReadOpDuration` main.go:1319、`PageCommand.Run` main.go:433）；`职责一句话` 0 处、占位门禁 0/0；索引 A/B 相同 160 主/92 子/41 参见且 `index_xrefs` 0 issues，术语表 134/131 条；公开入口 17+14+20+7+32=90 与覆盖 API 90 一致；质量 problems 0/0。

仍存问题：① A 的 `longform_rounds` 因 ch-3 flows 草稿使用真实字段 `freelist.pending` 被契约判未知而失败（`errors=1`/`rejected_drafts=1`，门禁 10/11）；B 同任务通过（6/6 accepted、0 errors、11/11），两次门禁不一致；生成阶段也有 `Tx.Commit`/`Tx.Check`/`sort.Interface`/`flag.FlagSet`/`BenchCommand.Run`/`Bucket.Stats` 等真实标识符被拒。② 确定性摘要仍见 `databas…`/`alloca…`/`… been …。` 词中截断与 `：—` 职责占位（10 处）。③ 句长/重复比相对 plan-119 上升；A/B token（78,002 vs 51,206）与费用（¥1.108679 vs ¥0.982349）差异较大。④ 两名独立盲评者尚未复评，plan-119/125 均保持进行中。


### plan-126 整改后确定性回归 r12（2026-12-19 北京时间）

按同一确定性协议（`core/book_benchmark.py --scaffold --source … --generate deterministic`）复跑 boltdb、C、Rust、Python retype，新增 `book_consistency` 门禁与 `metrics.coverage.mechanism` 读数：

| 语料 | 报告 | 章 | 总行（非空） | 覆盖 · 判定门禁 | `book_score` | 调用机制（可解析/总数 · 多跳 · 断链） | 失败 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| boltdb | `plan126-r12-boltdb.json` | 6 | 3,566（2,590） | 100% · 11/11 | 100.0 | 268/268 · 121 · 0 | 0 |
| C `data/tmp/c` | `plan126-r12-c.json` | 2 | 1,284（928） | 100% · 11/11 | 100.0 | 0/0 · 0 · 0 | 0 |
| Rust toydb | `plan126-r12-rust.json` | 7 | 4,458（3,309） | 100% · 11/11 | 100.0 | 33/177 · 7 · 144（gaps 记录） | 0 |
| Python retype | `plan126-r12-retype.json` | 6 | 3,723（2,803） | 100% · 11/11 | 100.0 | 0/12 · 0 · 12（gaps 记录） | 0 |

说明：`longform_rounds` 在无 LLM 报告时只报「no longform report」，不计入 11 个判定门禁；Rust/Python 适配器的断链路径作为 mechanism gaps 显式保留，不折叠进覆盖率。

### plan-126 整改后两次 LLM 复跑（2026-12-19 北京时间，待 blind re-score）

按 plan-119 同一命令对 boltdb 源快照（commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`）执行两次独立完整 `--generate llm` 受控构建（默认路由 `deepseek-main`/`deepseek-v4-flash`，0 失败行、无 fallback/请求补丁/长文兜底；临时脚手架书清理）：报告 `data/tmp/benchmarks/plan126-llm-{a,b}.json` 与原始 `-longform.json`/`-usage.jsonl`/`-ledger.jsonl`；手稿副本 `data/tmp/plan126-book-{a,b}/`；匿名盲评包 `data/tmp/plan126-blind/`（映射只在包外 `data/tmp/plan126-blind-mapping.json`）。

| 运行 | 章 | 非空行（叙述/代码） | 节/图/表 | 坐标 | 覆盖 · 机制 | `book_score` | 门禁（总/判定） | LLM 行/token/费用 | 耗时 | 长文（任务/调用/findings/errors） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6/6 | 2,668（1,407/796） | 157/21/50 | 1,216 | 100% · 268/268（多跳 121） | 100.0 | 11/12（判定 11/11；`longform_rounds` 失败） | 79 / 96,120 / ¥1.402775 | 163.355s | 6/21/79/1（accepted 5、rejected 1） |
| B | 6/6 | 2,710（1,449/796） | 157/21/50 | 1,228 | 100% · 268/268（多跳 121） | 100.0 | 11/12（判定 10/11；`book_consistency` 失败） | 82 / 54,624 / ¥1.056927 | 167.802s | 6/24/60/0（accepted 6） |

与 plan-125 A/B（5 章、2,037/2,054 非空行、129 节、18 图、39 表、678/700 坐标，门禁 10/11 与 11/11）对照：plan-126 增章至 6（db/tx/bucket/cursor/node/cmd 职责域）、图表与坐标显著增加，覆盖/`book_score` 保持 100%且新增机制覆盖 268/268 与 r12 一致；两次各新增 1 个不同门禁失败：A `longform_rounds` 把真实方法 `DB.Begin` 判为 `identifiers absent from facts/excerpts`，B `book_consistency` 命中 LLM 长文通用模板句“共同构成”。

质量与残留：句长 39.9/39.8、超长行 1/2、重复句 11（1.3%）/13（1.4%）、术语最少/总 22/211 与 22/216、练习 24/24、章长 352–604（均 444.7）/354–608（均 451.7）、`book_quality` problems 0/0；`book_consistency` A 0 矛盾、B 1 条；生成草稿拒收 A 18/78、B 9/81；长文模板退化 A 4/18、B 2/18 块；抽样表/引用仍在句中/词中截断（如 `50% bu`、`...on the。`、`sizes.The first node will。`）且 ch2–5“依赖协作关系”空标题；核心机制 `meta.write`/`Cursor.search` 仍未形成长文。两次均 `book_score` 100、覆盖 100%，自动稳定性未全部满足；两名独立盲评者尚未复评（待 blind re-score）。

### plan-127 整改后确定性回归 r13（2026-12-19 北京时间）

按同一确定性协议（`core/book_benchmark.py --scaffold --source … --generate deterministic`，临时书跑完清理）复跑 boltdb、C、Rust、Python retype；报告 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json`，四者 `book_score` 100.0、覆盖 100.0%、判定门禁 11/11（`book_consistency` 0 矛盾），与 r12 相比机制覆盖提升且无回归：

| 语料 | 报告 | 章 | 总行（非空） | 节/图/表 | 坐标 | 覆盖 · 门禁 | 机制（可解析/总数 · 多跳 · 断链） | 平均句长/重复句%/长行 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| boltdb | `plan127-r13-boltdb.json` | 6 | 3,757（2,740） | 157/21/50 | 1,318 | 100% · 11/11 | 279/279 · 127 · 0 | 40.9 / 2.4 / 0 |
| C `data/tmp/c` | `plan127-r13-c.json` | 2 | 1,459（1,123） | 49/6/11 | 306 | 100% · 11/11 | 0/0 · 0 · 0 | 36.7 / 1.7 / 0 |
| Rust toydb | `plan127-r13-rust.json` | 7 | 4,658（3,469） | 186/22/61 | 1,438 | 100% · 11/11 | 33/177 · 7 · 144（gaps） | 41.7 / 1.3 / 0 |
| Python retype | `plan127-r13-retype.json` | 6 | 3,744（2,818） | 152/14/41 | 853 | 100% · 11/11 | 0/12 · 0 · 12（gaps） | 38.4 / 1.4 / 0 |

相对 r12（boltdb 2,590 非空行/1,094 坐标/机制 268 多跳 121/句长 38.6；Rust 3,309；retype 2,803；C 928）：boltdb 机制与私有 helper 链增加（Open 等入口解析、路径中间 steps、机制档案 279 路径/多跳 127），可见证据与坐标同步上升，平均句长仍低于 45、重复句比≤2.4%、无长行；C/retype 平均句长/重复句均未退化，Rust 微升仍低于 45。报告与关键检查（`50% bu`/`：—`/空依赖标题/单位表非单调/跨章归属/未证实清理断言）已清零。**此次未运行真实 LLM 构建**（成本约束）；LLM 两次复跑与盲评复评在后续小节补充，plan-119/125/126/127 保持进行中。

### plan-127 整改后两次 LLM 复跑（2026-12-19 北京时间，待 blind re-score）

用当前工作树（plan-127 整改）对 boltdb 源快照（commit `fd01fc79c553a8e99d512a07e8e0c63d4a3ccfc5`）按同一命令执行两次独立完整 `--generate llm` 受控构建（仅 `--slug`/`--out` 不同；默认路由 `deepseek-main`/模型 `deepseek-v4-flash`，0 失败行、无 fallback/请求补丁；两次并发、各自独立脚手架，运行后清理）：报告 `data/tmp/benchmarks/plan127-llm-{a,b}.json` 与原始 `-longform.json`/`-usage.jsonl`/`-ledger.jsonl`；手稿副本 `data/tmp/plan127-book-{a,b}/`；匿名盲评包 `data/tmp/plan127-blind/`（映射只在包外 `data/tmp/plan127-blind-mapping.json`）。

| 运行 | 章 | 非空行（叙述/代码） | 节/图/表 | 坐标 | 覆盖 · 机制 | `book_score` | 门禁（总/判定） | LLM 行/token/费用 | 耗时 | 长文（任务/调用/findings/errors） |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6/6 | 2,921（1,661/796） | 157/21/50 | 1,421 | 100% · 279/279（多跳 127） | 100.0 | 11/12（判定 11/11；`longform_rounds` 6 errors） | 63 / 90,767 / ¥1.525563 | 194.466s | 6/6/0/6（accepted 0、rejected 6） |
| B | 6/6 | 2,926（1,666/796） | 157/21/50 | 1,409 | 100% · 279/279（多跳 127） | 100.0 | 11/12（判定 11/11；`longform_rounds` 6 errors） | 63 / 115,434 / ¥1.678227 | 191.791s | 6/6/0/6（accepted 0、rejected 6） |

与 plan-126 A/B（6 章、2,668/2,710 非空行、1,216/1,228 坐标、机制 268/268 多跳 121，门禁 11/12 与 11/12）对照：非空行增至 2,921/2,926（Δ5）、坐标 1,421/1,409、机制 279/279（多跳 127），`book_score` 100、覆盖 100%、`book_consistency` 0 矛盾两次一致；章节生成契约拒收从 18/9 降至各 2（A `sort.Interface`/`CLI`，B `之首`+`MVCC`/未证实清理+`meta.pageSize`）；但长文退化为两次 6 任务/6 调用/0 findings/6 errors：`ingest/longform_evidence.py` 新增 `mechanisms` 证据并把机制档案坐标写入提示词，任务 `anchors` 白名单仍只取 `evidence["anchors"]`，`longform_apply._citation_problems` 将 LLM 引用的真实机制坐标（如 `db.go:698`、`freelist.go:111`、`tx.go:457`）全部判为 `citations absent from the evidence`，长文三节回退确定性文本、评审未运行。

质量与残留：句长 38.9/38.5、超长行 3/4、重复句 16（1.2%）/13（0.9%）、术语最少/总 23/220 与 23/222、练习 24/24、章长 392–661（均 486.8）/393–658（均 487.7）、`book_quality` problems 0/0；`source_refs` 1,355/1,355 与 1,343/1,343 全有效；盲评缺陷复核旧错值/测试污染/占位/`：—`/`50% bu`/`sizes.The`/空标题/未证实清理断言均 0，术语表 132 条、索引 77 主/94 子/42 参见无重复，机制词频显著上升（split 19/16、spill 10/8、rebalance 24/22、Commit 51/54、`meta.write` 1/1、freelist 251/235、search 33/32）。仍存问题：① 长文 6/6 拒收回归阻塞自动长文（0 findings/0 评审）；② ch2–5「依赖协作关系」列 12 条却无条目（跨章去重删掉与 ch1 重复依赖行）；③ 生成契约残余误拒；④ 两名独立盲评者尚未复评（待 blind re-score）。

## 验收

- 基准协议与人工评分表可复跑，快照语料只落在 `data/tmp/`，不把陌生源码与生成书籍入库。
- Go/Java/Python 中型与大型仓库各轮实验自动产出 `book_score` / 覆盖 / 门禁 / 成本 / 耗时对比报告，可逐项定位缺口。
- boltdb 受控实验（确定性 + LLM 生成 + 长文审稿）与 H2 参照实验有前后读数、失败项清单与对应工具链修复记录。
- 重复实验质量读数稳定，修复回归测试与工具链门禁绿；未完成的后续能力回到台账立项。

## 事实位

`docs/plan/quality-benchmark/`；相关能力与口径见 `src/python/core/book_benchmark.py`、`docs/managements/benchmark-rubric.md`、`src/python/audit/book_score.py`、`src/python/audit/source_coverage.py`、`src/python/core/longform_rounds.py` 与 `src/python/core/actions.py`；plan-127 确定性报告见 `data/tmp/benchmarks/plan127-r13-{boltdb,c,rust,retype}.json`，LLM 复跑报告见 `data/tmp/benchmarks/plan127-llm-{a,b}.json`，手稿副本与盲评包见 `data/tmp/plan127-book-{a,b}/`、`data/tmp/plan127-blind/` 与包外映射 `data/tmp/plan127-blind-mapping.json`。
