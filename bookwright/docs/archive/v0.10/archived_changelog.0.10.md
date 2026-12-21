> 涵盖版本：0.10
> 归档时间：2026-12-21
## [0.10-dev]（已归档）


- **Python 注释词法边界与 Rust 原始字符串/属性测试（plan-94）**：`ingest/languages/python.py` 的 `_rule_comments` 改用 `tokenize` 识别真实注释，字符串内 `#` 不再误判为规则注释；补 Rust 原始字符串/属性文档边界与 Python 注释测试；`plan-94` 结项。
- **参照表达与机制图示的成书方法立项（plan-130）**：新增 `docs/plan/narrative-diagram-method/design.md` 与 `plan.md`，确定 `NarrativePlan`/`DiagramSpec` 数据契约、短标题与图例表达标准、配置/模板/基线三层落点，以及 Commit 单章样张内部验收顺序；`plan-129` 的 LLM 复跑与盲评节点暂停，由本计划样张门槛接管。
- **语言分析器黄金锁与契约测试**：新增 `test_language_inventory_golden.py`、`fixtures/golden/*` 与 `java-rules` 夹具，锁定各语言 inventory 形状与事实种类；`test_scenarios_matrix` 覆盖六语言 digest；补登 `plan-87`～`plan-90` 真实树验收条目。
