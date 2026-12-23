# plan-135：盲评缺口整改——从 63–69 分到 ≥80 的系统方案

> **状态：进行中**——子项 `plan-136/137/138/139` 与 WP-6 质量整改已落地；BoltDB 离线全链路 replay 两次通过；最新独立双盲评审 63.2/100、65.3/100 未达 80；WP-7 首批已工具链/模板整改已落地（参数/边归属/计数与索引/术语/单包图/机制句），仍需继续试点打磨；仍开：WP-7、SDS `ch-1` 单章叙事比与重新盲评。

## 当前范围

- 图示真实性：分层/类型/方法分图、真实调用点坐标、分支保真、去假边/自指边/方法混入、标签完整与图注去重。
- 机制叙事与覆盖：方法体证据、核心类型入口覆盖、步骤级机制/深读正文与机制深度门禁。
- 读者视图与模板：去内部刷新标记、小结重复/占位/断句/去重、练习与检查项按章差异化。
- 一致性与质量门禁：计数/图/机制/呈现/模板重复门禁、离线七维代理分与付费闸门、共享契约句级规则。

## 当前剩余（WP-7：双盲复评暴露）

- `rf-452` 机制解释深度：补双 meta/checksum、inline bucket、页布局、split/rebalance、freelist.release、rwlock/mmap 并生机制正文，机制深度门禁校验状态/分支/步骤。
- `rf-453` 图示/坐标/API/计数一致性：修错边归属、调用点/声明点混用、`Open` 签名、路径/入口计数与索引漏项。
- `rf-454` 可读性/模板/术语：去重复表与固定模板问句、修碎句/截断引文、空壳图、术语表定义与小结主题脱节。
- SDS `ch-1` 单章 `narrative_ratio` 提升到 ≥0.45；整改完成后先离线回放/门禁验证，再送双盲复评。
- 根因修复归 `plan-142`（机制段由模型重写）、`plan-143`（单章协议与自包含评审包）、`plan-144`（单章受控运行/预算），本项只维护盲评缺陷清单与验收标准，三者完成后再重新盲评。

## 验收

- 确定性基准 `book_score` 100、覆盖 100%、门禁全过、质量 `problems=[]`；`READ_CODES` 违规 0、逐章 `narrative_ratio` ≥0.45、机制深度 100%、`audit_exercises` 默认通过、`file_length` 清零。
- 两次 LLM 复跑保持 `book_score` 100、覆盖 100%、门禁 12/12、长文 0 errors；两名独立盲评均 ≥80 且无维度 <2、架构/覆盖/样板 ≥3。

## 事实位

`docs/plan/blind-review-remediation/`、`rf-437`、`rf-438`；实现入口 `src/python/ingest/{mechanism_dossier,narrative_plan,narrative_figures,chapter_body,chapter_sections,api_sections}.py`、`src/python/ingest/languages/_base.py`、`src/python/lib/{_llm_contract,_llm_prompts,_prose_format}.py`、`src/python/audit/{book_consistency,book_quality,book_score}.py`、`src/python/render/merge.py`。
