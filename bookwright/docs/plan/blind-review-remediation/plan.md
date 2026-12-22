# plan-135：盲评缺口整改——从 63–69 分到 ≥80 的系统方案

> **状态：进行中**——子项 `plan-136/137/138/139` 与 WP-6 核心工具链/模板修复已落地（`core_mechanism_paragraphs` `limit=10`、`style.json` `max_section_excerpts=1`、`audit/exercises.py` 按章数推导默认 floor）：BoltDB 确定性重建 `paid_gate --round 1` 通过（代理总分 `94.7 → 97.7/100`、6/6 离线门禁全过、`mechanism_depth_percent` `90.0% → 100.0%`、整体 `narrative_ratio` `0.397 → 0.475` / `ready: true`、`boilerplate` `5.00`、`readability` `3.81 → 3.92` 且确认 `read_violations: 0`、`exercises` 默认 floor `18` 通过 24/24）；后续通用短句重构已关闭 `rf-437`（与 `rf-438` 同入已修复）：BoltDB 代理 **99.9/100**（`readability` `4.94`、`avg_sentence_chars` `28.5`、整体 `narrative_ratio` `0.495`），跨仓 SDS（C）`readability` `4.22 → 4.67`、`narrative_ratio` `0.449 → 0.456`（`ready: true`）；后续拆出 `design_excerpts.py`（16 行摘录封顶，`design_sections.py` `1020→941`）与 `actions_dispatch.py`（`actions.py` `1005→986`）：BoltDB 全 6 章 `narrative_ratio ≥0.45`（`ch-1` 0.477、`ch-6` 0.469、整体 0.526）、`paid_gate --round 1` **99.9/100**；SDS 整体 `0.463`（`ch-1` `0.421`、`ready: true`）；仍开：`file_length` 余下 5 源码/2 测试文件分批拆分，以及在线两次 LLM 复跑与双盲评验收。

## 1. 当前验收基线

- 自动：`plan135-llm-a/b` 均 12/12、`book_score` 100、覆盖 100%、长文 0 errors；质量/一致性 problems 0。
- 盲评折算总分 63.2–69.5，未达 80；缺口集中在图示、机制深度、样板、可读与架构局部失真。

## 2. 待修缺口与根因

### 2.1 图示与表格（目标：3–4 分 → 4+）
- **模块/分层图语义错**：把方法当“核心类型/组件”，`Bucket ──声明──▶ Bucket.Bucket()` 是自反声明；图 1-1/1-2 出现源码不存在的 `Stats ──调用──▶ DB` 假边；图 6-1/6-2 方法节点混入核心类型且长名断行（`ReadOpDuratio / n()`）。
- **调用链路失真**：图 1-3 第 4/7/8 步坐标误指（`tx.go:571` 实为 `Tx.page`，`freelist.write`/`tx.write` 都写成 `db.go:1000`）；图 5-3 把 `rebalance` 互斥分支拼成顺序调用；图 3-3/6-3 每步坐标回填入口行。
- **模板图重复**：图 1-1 与 1-2 重复，逐章“读图/数据源/示意”注记相同；表 1.8.6 把普通注释（`Begin starts a new transaction.`）当不变量；`db.meta(). freelist` 多空格重复出现。

### 2.2 组件、数据模型、流程与经典设计覆盖（目标：3 → 4）
- 缺少 bolt 真正核心机制的步骤级解释：写时复制、双 meta 页切换与崩溃一致性、只读事务快照（`DB.txs`/`minid`）、`freelist.release` 的 pending→ids 时序；`freelist.allocate/free/read/write/reload/reindex`、`node.split/splitTwo/rebalance/spill`、页内布局偏移与 inline bucket 只在调用链/表格里点名。
- 深读单元选择偏心：`ch-3` 深读跳过 `Commit/rollback`，`ch-1` 未深读 `Open/meta`；`CheckCommand/InfoCommand/PrintMeta` 只有清单无流程。
- 跨章归属错位（`DB.page` 被写到第 5 章归属，正文实际第 1 章大量使用），`pgids` 既写“0 个公开入口”又列 `Len/Less/Swap`。

### 2.3 样板与占位率（目标：2–3 → 4）
- 每章同构的 4 道延伸思考、5 条检查清单、2 条常见误区、小结两句重复“本章覆盖 1 个包、4,564 行”；逻辑矛盾题（0 个失败入口仍要求“各举一例”）。
- `back/glossary.md` 自指条目（“`NewMain` 是 `NewMain` 的公开入口”），索引把所有方法一律指向 §N.7；全部图的“读图/数据源/示意”逐图重复。
- 盲评包直接复制章节原稿，105 处 `<!-- generated:... -->` 与 `<!-- 围栏 ... -->` 内部标记对评审可见（交付合并稿已去标记，但评审材料仍是原稿）。

### 2.4 可读性/叙事与准确性（目标：3–4 → 4）
- 机械断句普遍：“事务状态管理。页面分配与回收的职责”“再按项目内依赖与调用坐标下钻。”首句残缺；`ch-4`/`ch-6` 多段中途截断（“得到 p.”、“BenchCommand 是另一条主干。”）；`ch-6` 小结重复；计数冲突（ch6 路径 48 vs 46；Commit 30 vs 47）。

## 3. 整改工作包（顺序执行，离线验证）

### WP-1 图示生成重做（先做，当前最大扣分）
1. **分图分工**：`layers` 图只画包/职责层（含外部依赖说明只在首现章）；`structure` 图只放类型/函数节点，禁止方法节点混入；需要展示方法时另立 `methods` 分组或明确节点种类。删除“声明”自反边；边只能来自源调用行（caller→callee + 调用点行号），禁止凭单元字段造边。
2. **调用点坐标**：所有路径步锚点取真实调用点行（`steps[].rel:line`），不是入口行；`rebalance` 等分支按源码顺序区分 main/conditional，禁止把互斥分支画成线性顺序；图题路径条数=图内实际步数。
3. **长标签与换行**：节点标签按 `名(签名)` 完整显示或统一缩写规则（如保留后缀 `ReadOpDuration()`，禁止词中断行）；同一图超宽时改为多行卡片而非截断。
4. **图注/数据源去模板**：每图读图信息按图类型只出现一次（书首统一图例），单图只留必要的坐标/方向说明；删除“示意画法，不渲染单一源码声明”等生成器口吻。

### WP-2 机制叙事与覆盖（第二大扣分）
1. 新增通用 `mechanism_story` 证据层：从源码方法体提取每跳的调用点、条件分支、字段写入/读取、返回值/错误、断言，生成“输入→状态变化→分支→落点→代价”的步骤级中文段落（确定性 fallback），再让长文 LLM 在此基础上改写，禁止只写“记录 N 条路径/落点分布”。
2. 核心机制固定覆盖清单由章节选择器自动派生，不写死书籍专名：对每个核心类型取其入口方法（公开入口+主要内部方法，如 `allocate/free/read/write/release/split/spill/rebalance/Commit/rollback`），必须各有至少一段机制正文；对经典设计缺口（COW/双元页/快照回收/页布局）从源码类型与流程证据生成解释段，而不是术语点缀。
3. 深读单元选择按“最大类型 × 入口重要性 × 失败/不变量密度”排序，并记录覆盖审计（每个核心类型至少 1 个入口深读）。
4. 生成 glossary/index 时禁止自指（入口=类型自身名）与全指向固定小节；方法条目指向声明所在 §；术语释义从类型注释与 call 关系生成。

### WP-3 正文呈现与样板清理
1. **盲评材料与交付一致**：盲评包改为“读者视图”（或从合并稿生成），不得再携带 `generated:`/`围栏` 内部标记；保留手稿源标记仅用于刷新。
2. **模板句去同构**：延伸思考/检查清单/误区/小结不再用固定 4+5+2 句套名词；每章题目从本章机制/失败点/不变量/覆盖缺口派生不同动词与目标；消除“本章覆盖…”重复、逻辑矛盾题（无失败点时不得要求举例）、`db.meta(). freelist` 类断词空格。
3. **文字节奏**：修 `_prose_format`/`_sentences` 的句号误断，把“。”只在真实句末切分；增加段末收束检查，禁止“得到 p.”/“是另一条主干。”类半句结尾；每章控制生成术语（“机制档案/可证主干/落点分布在”降为偶发或删除）。

### WP-4 一致性与来源门禁（先补门禁再改内容）
1. **单一事实源**：章节内所有路径数/公开入口数/文件数/行数只能从 `evidence` 一次计算并写入，生成时禁止手写数字；修 `counts` 冲突（ch6 48/46、Commit 30/47、pgids 0/3、DB.page 跨章归属）。
2. **新增可红包门禁**（写入 `audit/book_consistency.py` / `audit/book_quality.py`，每项带回归用例）：
   - 图边与坐标：每条图边两端必须是合法单元、坐标必须来自真实调用点；模块图出现方法节点、自反声明边、假边、零边/重复图一律红；调用图步数/条数必须与证据一致；标签截断检测。
   - 机制深度：核心类型必须存在机制段落且覆盖入口方法名+状态/分支动作；只出现名称/调用链而不见状态变化与条件分支即红；不变量/失败表必须排除普通注释。
   - 计数一致：同一指标在所有章节/表格/图题中必须相等；跨章归属与 `chapters.packages` 一致。
   - 呈现/截断：禁止 `db.meta(). freelist` 类断词、句中截断、空逻辑练习题、自指术语、固定小节死链；盲评读者视图中标记数必须 0。
   - 样板率：精确重复的模板句/练习/误区/图注在各章间必须为 0（或低于可评审阈值），模板化行占比设上限并记入 `book_quality`。
3. 对所有上述缺陷建立回归夹具（可从当前盲评失败书的产物提取最小样例），每次改动先跑快层，不再靠盲评发现硬伤。

### WP-5 离线验收与付费闸门
1. **先跑确定性基准**（boltdb + C + Rust + retype + H2 脚手架）：`book_score` 100、覆盖 100%、12/12、质量 problems 0，且新门禁全绿；再跑本地 H2 内容门禁与全量单测。
2. **代理分预检**（零 LLM 费用）：用新门禁+启发式指标预判七维：图示（假边/错坐标/截断/节点类型）、覆盖（核心机制步骤段覆盖）、样板（重复率/标记数/自指）、可读（平均句长/断句/截断）、一致性（计数冲突）全部达标；任一未达标不得进入付费闸门。
3. **单次付费准入**：一次 LLM 复跑 + 自检报告通过后，才允许跑第二次 LLM 与两名盲评；若第一次自动门禁、契约拒收、长文 errors 或代理指标失败，立即停止，不浪费第二次费用与盲评。
4. **成本纪律**：每次付费复跑记录费用/用时到计划证据；同一缺陷未离线收敛前禁止重复复跑。

### WP-6 盲审前离线质量收口（BoltDB 验证样张）
1. **验证样张与边界**：以《BoltDB 源代码解析》（Go / `boltdb/bolt`）为固定验证书，可随时在 TUI 按 `5-5`、`1-1` 或 `1-2` 重建其手稿与产物；禁止靠手改该书 `meta/`、`book.toml`、`baselines/` 过关，所有整改必须落在 `src/python/` 工具链代码或 `src/python/lib/_defaults/` 下的 `base.json`、`book.toml.tmpl`、`style.json`、`templates.toml`、`language/*.json`、`baselines/` 模板种子，经 `template_sync`/脚手架传导。
2. **可读性清零（rf-437）**：重建后枚举 `book_proxy`/`book_score` 的 `READ_CODES` 违规（章、句、代码），在生成器/模板层修至 0 并补回归；代理可读性维度高于基线（当前 3.81/5）。
3. **逐章叙事比达标**：按 `book_quality.narrative_metrics` 重排支撑附录与机制叙事，使每章及整体 `narrative_ratio` ≥0.45（基线 0.397；缺口 ch-6 0.307、ch-1 0.341、ch-2 0.422、ch-3 0.443），同时保持源码覆盖 100%、`figure_facts`/`content_depth`/`source_refs` 通过。
4. **机制深度与阈值**：`mechanism_depth_percent` 从 90.0% 提到 100%（补齐核心入口步骤级机制链）；修正小书 `exercises_min_total` floor 口径（rf-438：脚手架按章数写入阈值或默认按章数推导，不再默认 50 误红 24 题）。
5. **工具链收口与复核**：拆分 `file_length` 超限文件/超长函数（当前 8 文件/12 函数），保持 `p0`/`p1`、`check_architecture`、文档/计划门禁及 `test_audit_book_consistency` 36 项绿；经 TUI 两次重建确认确定性读数一致并落盘证据。

## 4. 验收门槛

- WP-1～WP-4 的新门禁全部落地且有能红的回归用例；确定性五语料 `book_score` 100、覆盖 100%、门禁全过、质量 problems 0。
- 章节/图示/术语/索引：假边 0、错坐标 0、方法误入类型图 0、截断句 0、自指术语 0、固定模板重复 0、盲评视图内部标记 0；核心机制步骤级正文覆盖清单 100%。
- 付费验收：两次 LLM 复跑均 `book_score` 100、覆盖 100%、门禁 12/12、长文 0 errors、生成契约误拒已复核；两名独立盲评折算总分均 ≥80、无维度 <2、架构/覆盖/样板 ≥3（以 `benchmark-rubric.md` 为准）。
- WP-6：整改均在工具链或打包模板文件、BoltDB 书无专属配置补丁；重建样张 `READ_CODES` 0、逐章与整体 `narrative_ratio` ≥0.45、`mechanism_depth_percent` 100%（或 ≥95% 且有缺口清单）、离线代理高于所依据基线、`audit_exercises` 默认通过、`file_length` 清零、两次重建读数一致。
- 不再出现“每次只提 2–4 分再喊重跑”的循环：WP-5/WP-6 代理分、门禁与离线质量未达标前不启动付费复跑。

## 5. 事实位

`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`；证据 `data/tmp/plan135-blind/reviews/`、`data/tmp/benchmarks/plan135-llm-{a,b}.json`；实现入口 `src/python/ingest/{mechanism_dossier,narrative_plan,narrative_figures,chapter_body,chapter_sections,api_sections}.py`、`src/python/ingest/languages/_base.py`、`src/python/lib/{_llm_contract,_llm_prompts,_prose_format}.py`、`src/python/audit/{book_consistency,book_quality,book_score}.py`、`src/python/render/merge.py`。
