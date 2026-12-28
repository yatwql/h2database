# plan-135：盲评缺口整改——从 63–69 分到 ≥80 的系统方案

> **状态：进行中**

## 当前范围

- 图示真实性：分层/类型/方法分图、真实调用点坐标、分支保真、去假边/自指边/方法混入、标签完整与图注去重。
- 机制叙事与覆盖：方法体证据、核心类型入口覆盖、步骤级机制/深读正文与机制深度门禁。
- 读者视图与模板：去内部刷新标记、小结重复/占位/断句/去重、练习与检查项按章差异化。
- 一致性与质量门禁：计数/图/机制/呈现/模板重复门禁、离线七维代理分与付费闸门、共享契约句级规则。

## 当前状态

- 最新单章复评 recheck74 均值 71.4 未达 ≥80：系统地图与图 3-1/3-2 信息重叠、§3.5.2 事实表 `<br>` 大单元格可读性差、Commit 外公开入口深度不均、模板残留与个别坐标口径需清理。
- 整改在工具链/模板层收口，完成后先离线回放/门禁验证，再由 `plan-148` 复评；本项只维护盲评缺陷清单与验收标准。

## 单章测量复核与基线

- 自包含单章评审包与两级验收口径见 `docs/managements/benchmark-rubric.md` §1.2、§5 与 `docs/archive/v0.10/single-chapter-pilot-protocol/README.md`；生成命令为 `audit/review_packet.py --chapter <章节文件>`（目标章 + 书末术语表 + 被引用章节快照 + 书级目录 + 坐标源码快照，隔离基准报告/自动分/他评）。
- 单章可比基线为 64.2/100（整书双盲 63.2/100 与 65.3/100 的七维加权均分 61.0/95 折算）。
- 复核区分：测量偏差（缺术语表、缺被引用章节、缺书级地图、整书覆盖口径混用）由自包含单章包与 §5.3 维度边界消除；真实缺陷见本项当前剩余与 `review-findings.md`。

## 验收

- 确定性基准 `book_score` 100、覆盖 100%、门禁全过、质量 `problems=[]`；`READ_CODES` 违规 0、逐章 `narrative_ratio` ≥0.45、机制深度 100%、`audit_exercises` 默认通过、`file_length` 清零。

## 事实位

`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`；实现入口 `src/python/ingest/{mechanism_dossier,narrative_plan,narrative_figures,chapter_body,chapter_sections,api_sections}.py`、`src/python/ingest/languages/_base.py`、`src/python/lib/{_llm_contract,_llm_prompts,_prose_format}.py`、`src/python/audit/{book_consistency,book_quality,book_score}.py`、`src/python/render/merge.py`。
