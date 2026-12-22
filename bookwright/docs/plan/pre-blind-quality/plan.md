# plan-141：盲审前离线质量收口（BoltDB 书）

> **状态：进行中**——已落地：外部报告暴露的 5 个 `test_audit_book_consistency` 失败已修复（测试夹具补 `generated` 标记，36 passed）；仍开：可读性 `READ_CODES` 违规清零、逐章叙事比 ≥0.45、机制深度 90%→100%、小书习题 floor 口径收口、`file_length` 棘轮拆分与两次重建复跑。——付费 LLM 复跑与双盲评固定以《BoltDB 源代码解析》（Go / `boltdb/bolt`）这本书为样张，用户可随时在 TUI 按 `5-5`、`1-1` 或 `1-2` 重建其手稿与产物；进入 `plan-128`/`plan-135` 的 LLM 复跑与盲测前，先在本项把离线可读性与叙事缺口收口。
>
> 版本：v0.10-dev
> 定位：把“自动分高但盲审拉分”的离线风险单独关项；不改变 `plan-128`/`plan-135` 的最终付费复跑与双盲评验收归属。
>
> **整改边界**：BoltDB 书只作为验证样张（由 TUI `5-5`/`1-1`/`1-2` 重建），不得靠手改该书的 `books/.../meta`、`book.toml` 或 `baselines/` 过关。所有整改必须落在通用工具链代码（`src/python/`）或打包模板文件：书籍配置模板 `src/python/lib/_defaults/base.json`/`book.toml.tmpl`、风格模板 `src/python/lib/_defaults/style.json`、叙事/模板文件 `src/python/lib/_defaults/templates.toml`、语言包 `src/python/lib/_defaults/language/*.json`、基线模板种子 `src/python/lib/_defaults/baselines/`；如需改默认阈值或基线，同步修改模板与 `template_sync`/脚手架，使任意新书重建后自动生效。

## 现状

- 外部离线代理基线：BoltDB 书 6/6 离线门禁通过，代理总分 94.7/100（门槛 80.0），`paid_gate.py --round 1` 允许进入下一轮；architecture/diagrams/traceability/boilerplate 均满分。
- 盲审前风险集中在：readability 3.81/5（平均句长 38.1、重复比 0.2 已达标，扣分主要来自约 4 条 `READ_CODES` 违规，报告未列具体代码）；`narrative_ratio` 0.397 < 目标 0.45，缺口在 ch-6（0.307）、ch-1（0.341）、ch-2（0.422）、ch-3（0.443）；`mechanism_depth_percent` 90.0%（coverage 4.50/5）。
- 历史参照：此前 `plan135-llm-a/b` 自动 12/12 门禁与 `book_score` 100，独立盲评仅 63.2–69.5；因此代理分与自动门禁只作为必要门槛，不能替代读者视角的离线打磨。
- 其它待收口：6 章 BoltDB 书默认习题 floor=50 但实有 24 题（本书配置可覆盖为 24，脚手架/小书默认口径仍需修）；工具链 `file_length` 棘轮仍有超限文件与超长函数，`p1` 未全绿；报告暴露的 5 个 `test_audit_book_consistency` 失败已修复并验证 36 passed。

## 动作

1. **整改落点约束**：先在工具链代码或 `_defaults`/模板中实现并通过 `template_sync`/脚手架传导到 BoltDB 书，再经 TUI 重建验证；不得把修复写成 BoltDB 书的专属配置覆盖。
2. **可读性违规清零（rf-437）**：用当前工具链经 TUI `5-5`/`1-1`/`1-2` 重建 BoltDB 书，枚举 `book_proxy`/`book_score` 的 `READ_CODES` 违规（章、句、代码），在生成器/模板层修复至 0，禁止手改生成稿；补回归测试。
3. **逐章叙事比达标**：按 `book_quality.narrative_metrics` 的逐章读数重排生成结构——把 ch-1/2/3/6 中过重的 API 坐标表、源码围栏等支撑材料压缩为汇总或移到书末附录，增加机制叙事与解释性段落，使每章 `narrative_ratio` ≥0.45（整体 ≥0.45），同时保持源码覆盖 100%、`figure_facts`/`content_depth`/`source_refs` 通过。
4. **机制深度补口**：把 `mechanism_depth_percent` 从 90.0% 提到 100%（补齐核心类型入口与步骤级机制链），保持 `depth`/`coverage` 不退化。
5. **小书习题 floor 口径（rf-438）**：脚手架按章数写入可解释的 `book.toml` 习题阈值，或让 `audit_exercises` 默认 floor 对短书按章数推导；确保 6 章 BoltDB 书默认运行不再因 50 vs 24 误红，补单测与配置文档。
6. **工具链收口**：拆分 `file_length` 超限文件/超长函数（当前 8 文件超限、12 函数变长），保持 `p0`/`p1`、`check_architecture`、文档与计划门禁全绿；保留 `test_audit_book_consistency` 36 项回归绿。
7. **两次确定性复核**：用同一本书经 TUI 重建两次，确认确定性读数一致、无手改差异；记录代理分、各章 `narrative_ratio`、`READ_CODES` 与 `mechanism_depth_percent` 证据。

## 验收

- 整改全部落在 `src/python/` 工具链代码或 `src/python/lib/_defaults/` 模板文件（`base.json`/`style.json`/`templates.toml`/`language/`/`baselines/`），BoltDB 书 `meta/` 与 `book.toml` 无为本项手改的差异（重建只经 TUI `5-5`/`1-1`/`1-2`）。
- 经 TUI `5-5`/`1-1`/`1-2` 重建的 BoltDB 书：`check-book` 与内容门禁通过，源码覆盖 100%，`book_consistency` 0 违例，`READ_CODES` 违规 0，逐章及整体 `narrative_ratio` ≥0.45，`mechanism_depth_percent` 100%（或 ≥95% 且缺口有清单），离线代理总分与可读性维度均高于所依据的代理基线。
- `audit_exercises` 对 6 章 BoltDB 书默认通过（floor 口径有测试）；`file_length` 棘轮清零，`p0`/`p1` 与相关文档/计划门禁全绿。
- 两次重建读数一致并落盘证据；本项完成后才进入 `plan-128`/`plan-135` 的付费 LLM 复跑与双盲评。

## 前置

无；重建入口为 TUI `5-5`（构建产物）、`1-1`（LLM 分析）或 `1-2`（刷新书稿）。

## 事实位

- 报告与本项证据：`docs/plan/pre-blind-quality/plan.md`
- 缺陷台账：`rf-437`（可读性 `READ_CODES`）、`rf-438`（小书习题 floor）
- 付费复跑/盲评归属：`plan-128`、`plan-135`
