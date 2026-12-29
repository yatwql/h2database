# 规模感知章节规划与长文审稿编排（plan-116）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：章节预算随源码规模缩放，长文证据/审稿/修复形成有界闭环。
>
> **状态：已完成**

## 当前能力

- `chapter_plan`：`package_chapter_budget`/`unit_chapter_budget` 按包数、实质单元数与总行数缩放；极小包/单元按行下限合章，标题/简介由实质单元摘要与角色生成并保持唯一。
- `longform_evidence`/`longform_rounds`：按章节收集机制档案与源码证据，起草/三视角审稿/有界修复，契约与坐标白名单校验；`--apply` 经 `longform_apply` 只写通过复验的文本。
- 规划与审稿提示词、语言包、模板与配置同步；确定性回退保持可复跑。

## 验收

大仓库/大单包章节预算按公式放大且选择器恰好覆盖一次；极小包不产生空壳章；长文报告记录接受/拒绝/用量并可复跑；相关测试与文档/配置门禁通过。

## 事实位

`docs/archive/v0.10/longform-orchestration/`；`ingest/chapter_plan.py`、`ingest/longform_evidence.py`、`core/longform_rounds.py`、`core/longform_apply.py`。
