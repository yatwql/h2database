# plan-136：图示生成真实性与语义重做

> **状态：已完成**——图示生成按分层/类型/方法分图，调用点坐标与分支保真，假边/自指边/方法混入/标签截断/重复图有门禁。
>
> 版本：v0.10-dev
> 定位：图示生成真实性与语义重做的独立实施项；只改生成器与门禁，不改具体书/源码仓专名。

## 当前能力

- `ingest/narrative_plan.py`/`narrative_figures.py`/`architecture.py`/`figureblocks.py` 按分层、核心类型与主路径/条件分支生成图，边来自源码调用行与调用点坐标。
- 分支按源码区分 main/conditional；同书同图只出现一次，图注/数据源统一图例，不生成假边、自反边或方法混入类型图。
- `audit/book_consistency.py`/`audit/book_quality.py` 判红假边/自反边、方法混入类型图、坐标不在源码、步数/条数不符、标签截断、零边/重复图。

## 验收

所有图边可回溯到源调用行，调用步坐标命中真实调用点；分支语义测试通过；确定性语料 `book_score` 100、覆盖 100%、门禁全过；回归用例通过。

## 前置

无（`plan-135` 的图示缺口）。

## 事实位

`docs/archive/v0.10/diagram-truth/`；实现 `src/python/ingest/{narrative_plan,narrative_figures,architecture,figureblocks}.py`、`src/python/audit/{book_consistency,book_quality}.py`。
