# 规模感知章节规划与长文审稿修复编排（plan-116）

> **状态：已完成**——确定性章节规划把固定拆分/分章上限换成按实质单元数与行数缩放的通用预算（小仓库保持旧下限、大仓库可到多章架构/领域划分），多包确定性与单包拆分标题/简介汇总前两个实质单元、摘要与角色并保证唯一；新增 `ingest/longform_evidence.py` 证据上下文缝与 `core/longform_rounds.py` 只读编排（`architecture`/`flows`/`tradeoffs`/`section` 起草并过契约与坐标白名单、三视角逐字引用审校、带 findings 有界修复重试、跨视角/各轮去重、确定性报告写 `state/longform-report.json`）。真实 provider 的长文复跑读数已由 plan-118 补记（6 任务/24 调用/94 findings/0 errors，自动长文无需兜底）；人工抽检仍待补；活动 boltdb 书保持现状未重生成。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**规模感知章节规划与长文审稿修复编排的设计与判据**——预算缩放、证据缝与有界修复。

## 现状

plan-115 的语义章节规划改善了提示词与证据，但确定性拆分仍是硬上限：单包/主导包最多 4 章、多包最多 6 章，58 包 / 23 万行规模的仓库只能得到 6 个包章节；多包确定性标题只点首个包与角色，大章易出现泛化标题。长文证据叙事已有 `architecture`/`flows`/`tradeoffs`/`section` 提示词与契约和 `core/review_rounds.py` 只读审稿，但缺少把「按证据起草 → 契约校验 → 多视角审稿 → 带 findings 修复 → 去重报告」串起来的用户可运行编排。

## 动作

- **规模感知章节规划**（`ingest/chapter_plan.py`、`data/language/zh.json` 与打包默认语言包、`lib/_llm_prompts.py`）：删除固定 4/6 章上限，改为 `package_chapter_budget`（`max(4, min(12, ceil(substantive_units / 6)))`，无单元以包数为底）与 `unit_chapter_budget`（`max(4, min(8, ceil(substantive_units / 8)))`），两者受 `ceil(总行数 / 40)`（`MIN_CHAPTER_LINES`）约束，避免极小包/短单元产生空壳章；多包聚类与均衡打包、同文件簇、小桶合并、确定性平局、`_scope` 选择器覆盖与 LLM 计划校验沿用原契约；主导包拆出后的其余包按同一多包预算打包而非逐包成章。多包章标题/简介汇总组内前两个实质单元及其摘要与角色（截断后仍保证标题唯一）；`plan` 提示词改为按源码规模决定章数（小仓库 2–4 章，大仓库可到 12 章左右）而不再写死 2–6 章。
- **长文审稿修复编排**（`src/python/ingest/longform_evidence.py`、`src/python/core/longform_rounds.py`、`src/python/lib/_entries.py`）：证据缝读取 `state/outline.json`（缺失时可从清单只读构建），复用 `outline`/`design_sections`/`source_model` 产出 `architecture`/`flows`/`tradeoffs` 与顶部 `section` 任务的提示词事实、确定性回退、符号与允许坐标。核心编排（遵守依赖矩阵，以子进程调用证据缝）逐任务：用语言包提示词起草 → 清洗并过 `_llm_contract` 长度/段落/未知数字/事实引用契约与证据坐标白名单（证据外 `file:line` 拒收并回退确定性文本，错误入报告）→ 以 `review_technical`/`review_structure`/`review` 三视角审校草稿并逐字引用过滤 → 合并去重（`file/chapter/section/quote/reason`，记录多视角与多轮）→ 有 findings 且未达 `--rounds` 上界时带 findings 发起修复、重过同一契约并再审（最多 `--rounds - 1` 次）→ 写确定性只读报告 `state/longform-report.json`；支持 `--chapter`/`--section`/`--rounds`/`--dry-run`/`--json`，模型调用全量入账，缺 provider/缺手稿/缺证据/拒绝稿均干净退出并给出码与信息；不提供 `--write`，默认只读，不改手稿、基线与门禁结论（通过校验的草稿留在报告中供人工应用）。
- **测试与文档**：`test_ingest_chapter_plan.py` 新增 64 单元单包（8 章）、58 包大仓库（12 章、选择器全覆盖、标题唯一且含实质单元）、极小包/单元按行下限合章与预算函数测试；新增 `test_core_longform_rounds.py` 覆盖证据外坐标拒收/确定性回退、三视角聚合去重与有界修复、修复被拒保留原稿、section 任务提示词、dry-run 不调用不写盘、provider 失败与审稿回稿不可用、缺失证据/用法错误退出 2；同步 `folder.md`（入口/测试登记与套件数）、`technical.md`（公式与编排）、`testplan.md`、`scripts-and-reference.md`、`how-to-use-cli.md`、`changelog.md` 与 `plan.md`（定位 `plan-116` 已完成）。
- **活动 boltdb 书**：未重生成（新预算会把单包 66 实质单元从 4 章拆到 8 章并新增多章，现有 5 章手稿与基线会失配）；保持现状，预期效果按合成 58 包/大单包回归覆盖。

## 验收

- 大仓库/大单包合成清单：章节数按公式放大（单包 64 单元 → 8 章；58 包 × 6 单元 → 12 章），全部选择器恰好覆盖一次；标题/简介含前两个实质单元摘要与角色、标题互不重复且可复现；极小包/单元按行下限合章不产生空壳章；原有小仓库测试与 LLM 计划校验/回退不变；提示词不再写死 2–6 章。
- `core/longform_rounds.py`：对每个选中任务用对应提示词与契约起草，证据外坐标被拒并回退确定性文本；三视角审稿只保留逐字引用 findings 并跨视角/各轮去重；有 findings 时有界修复（不超过 `--rounds - 1` 次）并重新校验与审稿；`--dry-run` 不调用模型不写报告；provider 失败、审稿回稿不可用、缺手稿/证据/非法参数均干净退出且不改手稿；报告确定性可复跑且含调用/拒绝/去重/错误计数。
- 新增/更新测试、ruff、`check_architecture --json`、`plan_coverage`、`doc_drift`、`doc_registry`、`gate_trace`、`traces`、`script_contract`、`web_routes`、`file_length --json` 通过；未提交、未触碰活动 boltdb 手稿。

已满足：上述实现与测试已落地；章节规划三条规模/标题/下限测试与长文编排 8 项测试通过；工具链门禁已跑并绿；活动 boltdb 书保持未改。仍开：真实 provider 的长文质量对比、修复轮实际收益与人工抽检留待有真实调用窗口时执行。

## 事实位

`docs/plan/longform-orchestration/`；实现见 `src/python/ingest/chapter_plan.py`、`src/python/ingest/longform_evidence.py`、`src/python/core/longform_rounds.py`、`src/python/lib/_entries.py`、`src/python/lib/_llm_prompts.py`、`data/language/zh.json` 与 `src/python/lib/_defaults/language/zh.json`；测试见 `src/test/test_ingest_chapter_plan.py` 与 `src/test/test_core_longform_rounds.py`；文档见 `docs/managements/technical.md`、`docs/managements/testplan.md`、`docs/managements/folder.md`、`docs/manuals/scripts-and-reference.md`、`docs/manuals/how-to-use-cli.md`、`docs/managements/changelog.md` 与 `docs/managements/plan.md`。
