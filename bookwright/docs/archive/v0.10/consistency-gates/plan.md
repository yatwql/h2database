# plan-139：一致性门禁与离线代理分闸门

> **状态：已完成**——计数/图/机制/呈现/模板重复门禁、离线七维代理分与付费闸门、共享契约规则已落地；付费前先过离线门禁与代理分。
>
> 版本：v0.10-dev
> 定位：一致性门禁与离线代理分闸门的独立实施项；为 `plan-136/137/138` 提供统一口径与门禁，并定义付费复跑准入。

## 当前能力

- `audit/book_consistency.py`/`audit/book_quality.py` 校验计数一致、图边/坐标可回溯、节点类型/标签截断、机制深度、模板/自指/断词/截断/逻辑题、读者视图标记为 0、模板化行占比上限。
- `lib/_prose_rules.py` 统一契约与审计的句级残句规则；`lib/_llm_contract.py` 复用同一事实源并记录接受/拒绝响应。
- `audit/book_proxy.py` 输出离线七维代理分与离线门禁；`audit/paid_gate.py` 以离线门禁、回放样本与前一轮 draft 拒收为付费闸门。

## 验收

门禁均有能红的回归用例；确定性语料 `book_score` 100、覆盖 100%、质量 `problems=[]`；离线代理报告可复跑并列出各维读数与阈值；未达标时 `paid_gate` 拒绝并说明原因。

## 前置

`plan-136`、`plan-137`、`plan-138` 的生成改动已落地。

## 事实位

`docs/archive/v0.10/consistency-gates/`；实现 `src/python/audit/{book_consistency,book_quality,book_score,book_proxy,paid_gate}.py`、`src/python/core/book_benchmark.py`、`src/python/lib/{_prose_rules,_llm_contract,_llm_replay}.py`。
