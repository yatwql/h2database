# 三次盲评缺陷整改（plan-127）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：机制档案深度、生成契约残余与格式清理；当前状态与剩余验收指向 plan-128。
> **状态：已完成**——机制档案、契约、路径解析与格式边界已落地；最终 LLM 复跑与独立盲评验收统一由 plan-128 执行。

## 当前结论

- `ingest/mechanism_dossier.py` 从调用链、不变量/失败与完整摘录生成机制档案，区分可证主干与条件/失败分支，并进入机制总览、长文证据与提示词。
- `_llm_contract` 接受事实命名空间限定名与引用，拒绝未证实断言/占位/半截句；`_syntax`/`_clip`/`_sentences` 修正句切分与词截断。
- 表格、逐类导读与跨章索引按真实规模/主责排序并参数化去重；路径解析补中间跳与字面量绑定；回归测试与确定性基准通过。

## 验收

机制档案、契约与一致性回归通过；确定性语义基准 `book_score` 100、覆盖 100%、文档/配置门禁绿。最终 LLM 复跑与两名独立盲评 ≥80 由 plan-128 完成。

## 事实位

`docs/archive/v0.10/blind-review-fixes-3/`；实现见 `ingest/mechanism_dossier.py`、`lib/_llm_contract.py`、`ingest/languages/` 与 `src/test/`。
