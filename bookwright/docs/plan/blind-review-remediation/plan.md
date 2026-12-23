# plan-135：盲评缺口整改——从 63–69 分到 ≥80 的系统方案

> **状态：进行中**

## 当前范围

- 图示真实性：分层/类型/方法分图、真实调用点坐标、分支保真、去假边/自指边/方法混入、标签完整与图注去重。
- 机制叙事与覆盖：方法体证据、核心类型入口覆盖、步骤级机制/深读正文与机制深度门禁。
- 读者视图与模板：去内部刷新标记、小结重复/占位/断句/去重、练习与检查项按章差异化。
- 一致性与质量门禁：计数/图/机制/呈现/模板重复门禁、离线七维代理分与付费闸门、共享契约句级规则。

## 当前剩余

- `rf-452` 机制解释深度：补双 meta/checksum、inline bucket、页布局、split/rebalance、freelist.release、rwlock/mmap 并生机制正文，机制深度门禁校验状态/分支/步骤。
- `rf-453` 图示/坐标/API/计数一致性：修错边归属、调用点/声明点混用、`Open` 签名、路径/入口计数与索引漏项。
- `rf-454` 可读性/模板/术语：去重复表与固定模板问句、修碎句/截断引文、空壳图、术语表定义与小结主题脱节。
- SDS `ch-1` 单章 `narrative_ratio` 提升到 ≥0.45；整改完成后先离线回放/门禁验证，再送双盲复评。
- 根因修复归 `plan-142`（机制段由模型重写）、`plan-143`（单章协议与自包含评审包）、`plan-144`（单章受控运行/预算），由 `plan-145`→`plan-149` 链推进；本项只维护盲评缺陷清单与验收标准，`plan-145`→`plan-149` 完成后重新盲评。

## 单章测量复核与基线

- 自包含单章评审包与两级验收口径见 `docs/managements/benchmark-rubric.md` §1.2、§5 与 `docs/plan/single-chapter-pilot-protocol/README.md`；生成命令为 `audit/review_packet.py --chapter <章节文件>`（目标章 + 书末术语表 + 被引用章节快照 + 书级目录 + 坐标源码快照，隔离基准报告/自动分/他评）。
- 单章可比基线为 64.2/100（整书双盲 63.2/100 与 65.3/100 的七维加权均分 61.0/95 折算）。
- 复核区分：测量偏差（缺术语表、缺被引用章节、缺书级地图、整书覆盖口径混用）由自包含单章包与 §5.3 维度边界消除；真实缺陷仍是机制深度、图示/坐标/计数一致性、模板与术语定义、术语表条目无定义（`rf-452`/`rf-453`/`rf-454`）。

## 验收

- 确定性基准 `book_score` 100、覆盖 100%、门禁全过、质量 `problems=[]`；`READ_CODES` 违规 0、逐章 `narrative_ratio` ≥0.45、机制深度 100%、`audit_exercises` 默认通过、`file_length` 清零。
- 两次 LLM 复跑保持 `book_score` 100、覆盖 100%、门禁 12/12、长文 0 errors；两名独立盲评均 ≥80 且无维度 <2、架构/覆盖/样板 ≥3。

## 事实位

`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`；实现入口 `src/python/ingest/{mechanism_dossier,narrative_plan,narrative_figures,chapter_body,chapter_sections,api_sections}.py`、`src/python/ingest/languages/_base.py`、`src/python/lib/{_llm_contract,_llm_prompts,_prose_format}.py`、`src/python/audit/{book_consistency,book_quality,book_score}.py`、`src/python/render/merge.py`。
