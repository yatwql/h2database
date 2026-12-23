# plan-141：付费复跑前离线仿真与契约闭环

> **状态：已完成**——离线回放硬闸门、接受/拒绝原文留存、真实语料导出、replay provider 与 `llm_replay_sim` 全链路仿真均落地；`rf-444/445/446/447/448` 收口，`llm_replay_sim` 两次全链路回放均为 12/12、`book_score` 100、质量 `problems=[]`、`rejected_drafts=0`、长文 0 errors。本项作为 `plan-128/135` 付费前硬前置已完成，最终盲评归 `plan-128/135`。
>
> 版本：v0.10-dev
> 定位：付费复跑前必须通过离线回放闸门，禁止把付费运行当集成测试。

## 当前能力

- `paid_gate.py` 接入 `lib/_llm_replay.verify()`，已知付费失败样本不能按预期被拒收则拒绝付费；报告输出 `replay` 状态。
- `_llm_contract.record` 保存被拒/接受草稿原文，`audit/llm_corpus.py` 导出 `kind: replay` 语料；`_llm.py` 支持 `BOOKWRIGHT_LLM_REPLAY` 强制回放。
- `audit/llm_replay_sim.py` 在临时树副本上回放全链路并拒绝空语料、零调用或草稿拒收；原书不被写入。
- 长文草稿/修复契约拒收走确定性回退并只计 `rejected_drafts`；章号化术语模板消除跨章模板重复。

## 验收

离线回放测试、真实语料导出与全链路仿真两次一致通过（12/12、`book_score` 100、质量 `problems=[]`、`rejected_drafts=0`、长文 0 errors）；未经用户确认不启动付费复跑。

## 事实位

`docs/plan/offline-paid-replay/`、`rf-444`、`rf-445`、`rf-446`、`rf-447`、`rf-448`。


## 后续依赖

本项保持已完成，不回退；但 `plan-142` 改变机制段 prompt 与契约后，需把新输出纳入本项建立的 replay 语料/契约验证，并在 `plan-143` 的单章协议和 `plan-144` 的单章作用域下复用，不另开重复闸门。
