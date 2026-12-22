# plan-141：付费复跑前离线仿真与契约闭环

> **状态：进行中**——已落地：`lib/_llm_replay.py` + `_defaults/llm_replay.json` 将首轮付费失败样本纳入 `paid_gate.py` 硬门槛，`_llm_contract.record` 保存被拒/接受草稿原文供离线回放，`_llm.py` 新增 `replay` provider；`rf-446` 长文拒收确定性回退语义与 `rf-447` 章号化术语对照模板已修复；已实现：受控真实运行 `paid-corpus-r1` 通过 12/12 并导出 78 接受/2 拒绝真实语料（`rf-448` 语料已取得）；已校准 2 条真实契约拒收（`Cursor.seek` 未在摘录、`s.X, other.X` 占位符：语言包护栏 + 回放夹具）；仍开：下一次真实运行复核 `rejected=0` 及两次全链路 replay 离线仿真；本项是 `plan-128/135` 付费前的硬前置，不替代 `plan-118` 的基准尺子与最终盲评验收。——付费闸门不能只检查确定性代理分；必须先离线证明 LLM 路径的契约、长文和模板质量，否则不花下一次模型费用。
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
