# plan-141：付费复跑前离线仿真与契约闭环

> **状态：已完成**——离线回放硬闸门、接受/拒绝原文留存、真实语料导出、replay provider 与 `llm_replay_sim` 全链路仿真均落地；`paid-corpus-r1` 导出 78 接受/2 拒绝、`paid-calib-r1b` 导出 77 接受/3 拒绝（review 丢弃），`llm_replay_sim` 两次全链路回放均为 12/12、`book_score` 100、质量 `problems=[]`、`rejected_drafts=0`、长文 0 errors；`rf-444/445/446/447/448` 全部收口。本项作为 `plan-128/135` 付费前硬前置已完成，最终盲评归 `plan-128/135`。
>
> 版本：v0.10-dev
> 定位：把“付费复跑当集成测试”的反模式关掉；任何付费前先在离线回放中复现并通过。

## 动作
1. 离线硬闸门（`rf-444`）：`paid_gate.py` 增加 `_llm_replay.verify()`，任一已知失败样本不能按预期被拒收就拒绝付费；测试与报告输出 `replay` 状态。
2. 失败原文留存（`rf-445`）：`_llm_contract.record` 对 rejected 草稿写 `state/llm-rejected/<digest>.txt` 并在 ledger 记录 `response_path`，后续失败可离线复现。
3. 长文拒收语义（`rf-446`）：明确契约拒收的受限修复/确定性回退与 gate 计数，消除单次拒收导致整轮 `longform_rounds` error 的路径，并按回放验证。
4. 质量门禁（`rf-447`）：把 `quality.cross_chapter_template_lines` 纳入离线付费前检查，修生成模板重复根因。
5. 全链路离线仿真：用 `audit/llm_replay_sim.py` 与真实响应导出的 replay fixture 在 BoltDB 临时副本跑 `analyze-llm → longform_rounds → 全门禁`，要求 `12/12`、`rejected=0`、`longform errors=0`、`book_consistency=0`、`quality problems=0`，两次结果一致后才冻结候选进入付费；未经用户确认不启动付费复跑。

## 验收
- 上述 `rf-444/445/446/447` 全部闭合，离线回放测试与 parity 测试通过；全链路离线仿真在 BoltDB 样张上两次一致通过且无新增技术债。
- `paid_gate.py` 拒绝存在未通过 replay 的候选；付费复跑前留存证据与审批记录。

## 事实位
`docs/plan/offline-paid-replay/`、`rf-444`、`rf-445`、`rf-446`、`rf-447`。
