# plan-135：盲评缺口整改（机制深度、图示与自洽性）

> **状态：进行中**

## 当前范围

- 图示真实性：分层/类型/方法分图、真实调用点坐标、分支保真、去假边/自指边/方法混入、标签完整与图注去重。
- 机制叙事与覆盖：方法体证据、核心类型入口覆盖、步骤级机制/深读正文与机制深度门禁。
- 读者视图与模板：去内部刷新标记、小结重复/占位/断句/去重、练习与检查项按章差异化。
- 一致性与质量门禁：计数/图/机制/呈现/模板重复门禁、离线七维代理分与付费闸门、共享契约句级规则。

## 当前状态

- 第 3 章 recheck83 受控复评达标：三评 77.9/88.4/86.3，均值 84.2、中位 86.3；各维 ≥3、无维度 <2；12/12 门禁、`book_score` 100、覆盖 100%、质量 `problems=[]`、零拒收；`rf-476` 已修复。
- 剩余：整体 `narrative_ratio` 0.422、逐章最低 0.368（未达 ≥0.45）；recheck83 指出的 §3.5.2 事实表 `<br>` 大单元格可读性、图 3-1/3-2 信息重叠与路径条数口径、注释摘录截断与符号命名口径仍待收口，与 `plan-152` 联动。

## 单章测量复核与基线

- 单章复核使用自包含评审包，口径见 `docs/managements/benchmark-rubric.md` §1.2、§5；生成命令为 `audit/review_packet.py --chapter <章节文件>`（目标章 + 书末术语表 + 被引用章节快照 + 书级目录 + 坐标源码快照，隔离基准报告/自动分/他评）。
- 复核区分测量偏差与真实缺陷；真实缺陷见本项当前剩余与 `review-findings.md`。

## 验收

- 确定性基准 `book_score` 100、覆盖 100%、门禁全过、质量 `problems=[]`；`READ_CODES` 违规 0、逐章 `narrative_ratio` ≥0.45、机制深度 100%、`audit_exercises` 默认通过、`file_length` 清零；受控单章复评三评均值/中位 ≥80 且无维度 <2、架构/覆盖/样板 ≥3（按 `plan-153` M2）。

## 事实位

`docs/plan/blind-review-remediation/`、`docs/archive/v0.10/review-quality-loop/plan.md`；实现入口 `src/python/ingest/{mechanism_dossier,narrative_plan,narrative_figures,chapter_body,chapter_sections,api_sections}.py`、`src/python/ingest/languages/_base.py`、`src/python/lib/{_llm_contract,_llm_prompts,_prose_format}.py`、`src/python/audit/{book_consistency,book_quality,book_score}.py`、`src/python/render/merge.py`。
