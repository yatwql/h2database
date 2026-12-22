# plan-136：图示生成真实性与语义重做

> **状态：已完成**——盲评在图示维度仅 2–3 分：模块图把方法当组件、出现 `Stats → DB` 假边、`Bucket ──声明──▶ Bucket.Bucket()` 自反边、`ReadOpDuratio / n()` 断词、图 1-3 多处坐标误指、图 5-3 把互斥分支排成顺序、图 3-3/6-3 步坐标回填入口行。
>
> 版本：v0.10-dev
> 定位：`plan-135` WP-1 的独立实施项；只改生成器与门禁，不改具体书/源码仓专名。

## 现状

`ingest/narrative_plan.py`、`ingest/narrative_figures.py`、`ingest/architecture.py`、`ingest/figureblocks.py` 生成的图仍混用包/类型/方法语义，边来自不完整的启发式；`call_plan` 的调用名与源码链坐标有时无法对齐；调用流渲染与分支语义未保真。确定性测试与 `book_consistency` 现有检查无法拦住上述缺陷。

## 动作

1. **分图职责**：`layers` 图只画包/职责层；`structure` 图只放类型/函数节点，禁止方法混入；方法另立 `methods` 类或独立图。删掉“声明”自反边，所有边只允许来自源码调用行（caller→callee + 调用点 `rel:line`）。
2. **调用点坐标**：路径步骤的锚点一律取调用点行（`steps[].rel:line`），禁止回填入口行；调用名与声明按“同包优先 + 精确 owner”解析；`rebalance` 等按源码分支区分 main/conditional，禁止把互斥分支画成线性顺序；图题路径条数与实际步数一致。
3. **标签与版式**：节点标签按统一规则保留完整签名或规范缩写，禁止词中断行；超宽图改多行卡片；同书同图只出现一次，图注/数据源在书首统一图例，单图不再逐图重复生成器口吻。
4. **门禁与夹具**：在 `audit/book_consistency.py`/`audit/book_quality.py` 增加：假边/自反边、方法混入类型图、坐标不在源码、步数/条数不符、标签截断、零边/重复图判红；用盲评失败样例建回归夹具。

## 验收

- 所有图边均能回溯到源调用行，调用步坐标命中真实调用点；分支语义测试通过；模块/类型/方法节点种类不混。
- 盲评失败样例上的每条错误（`Stats→DB`、`tx.go:571`、`db.go:1000` 双错、图 5-3 顺序、图 6-1/6-2 断行与混类）都被新门禁判红且修复后不复发。
- 确定性五语料 `book_score` 100、覆盖 100%、门禁全过；`test_ingest_narrative_plan.py` 等新增用例通过。

## 前置

无（`plan-135` 的图示缺口）。

## 事实位

`docs/plan/diagram-truth/`；实现 `src/python/ingest/{narrative_plan,narrative_figures,architecture,figureblocks}.py`、`src/python/audit/{book_consistency,book_quality}.py`；证据 `data/tmp/plan135-blind/reviews/`。
