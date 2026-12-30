# 唯一 ChapterModel 与章节事实图（plan-156）

> **状态：进行中**

## 现状

已新增 `ingest/chapter_model.py`（全单元名册、文件公开入口、路径/主单元可 JSON 导出），`chapter_scope` 与 `narrative_layers` 已接入；章题点名单元优先作为主单元。字段、路径、分支/清理、图示边与主机制尚未完全收口到模型，第6章标题/主机制/依赖分类冲突见 rf-529。

## 动作

在 `ingest` 建立每章唯一的 `ChapterModel`/事实图：从 outline/inventory 计算单元分类口径换算、字段、公开入口、路径、分支/清理动作、图示边、主单元与标题主线；所有正文、表格、图示、索引与术语表只读模型节点；删除旁路硬编码与重复计数。

## 验收

每章模型可导出 JSON 并附坐标；首节、分类表、图示、表格、索引/术语表计数完全相等且给出「全单元/核心单元/公开入口」换算；负例测试证明模型变化时各节同步变化；第 1/6 章试点无计数矛盾。

## 前置

无（复用 `chapter_facts`/`outline`/`chapter_units`）。

## 运行方式

先在隔离副本导出 `ChapterModel` JSON 并核对跨节计数等式，再验证模型变化时各节同步；模型改动配套负例测试与重建对照。

## 事实位

`docs/plan/chapter-model/`、`src/python/ingest/`。
