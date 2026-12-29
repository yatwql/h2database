# 二次盲评缺陷整改（plan-126）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：数据口径、正文模板、流程覆盖与跨节一致性整改；当前状态与剩余验收指向 plan-128。
> **状态：已完成**——统一依赖/入口/计数口径、跨节一致性门禁与机制覆盖已落地；最终 LLM 复跑与独立盲评验收统一由 plan-128 执行。

## 当前结论

- 模块/包依赖、公开入口与跨章归属由同一 `source_model` 口径输出；`audit/book_consistency.py` 校验跨节数字、引用、索引与模板文案一致。
- `chapter_plan`/`mechanism_dossier` 按调用图与机制社区组织章节与机制档案；Go 适配器支持私有/同类型多跳调用解析。
- 长文契约、截断与 fallback 改为证据驱动并保留完整句/坐标；相关回归测试与多语言确定性基准通过。

## 验收

跨节一致性、机制覆盖与依赖/入口计数回归通过；确定性基准全部覆盖 100%、门禁与文档/配置门禁绿。最终 LLM 复跑与两名独立盲评 ≥80 由 plan-128 完成。

## 事实位

`docs/archive/v0.10/blind-review-fixes-2/`；实现见 `ingest/`、`audit/book_consistency.py`、`lib/_llm_contract.py` 与 `src/test/`。
