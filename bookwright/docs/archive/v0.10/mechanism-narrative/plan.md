# plan-137：核心机制步骤叙事与覆盖

> **状态：已完成**——机制证据层从方法体提取调用点/分支/状态/错误并生成步骤级机制正文；核心类型入口覆盖与机制深度门禁已落地。
>
> 版本：v0.10-dev
> 定位：核心机制步骤叙事与覆盖的独立实施项；生成通用能力，不写具体书/仓专名。

## 当前能力

- `mechanism_dossier`/`design_sections`/`narrative_plan` 从方法体提取每步调用点、条件分支、字段读写、返回值/错误与不变量，生成步骤级段落与确定性 fallback。
- 核心机制覆盖清单按类型/方法职责自动派生；深读按最大类型×入口重要性×失败/不变量密度排序，核心类型入口有覆盖。
- 机制深度判据要求核心类型存在机制正文并覆盖入口方法名与状态/分支动作；失败/不变量表排除普通注释。

## 验收

核心机制在各章正文有步骤级解释与可核对坐标，覆盖清单 100%；深读每章覆盖主要入口，无半句截断；确定性语料 `book_score` 100、覆盖 100%、门禁全过。

## 前置

无（`plan-135` 的机制深度缺口）。

## 事实位

`docs/archive/v0.10/mechanism-narrative/`；实现 `src/python/ingest/{mechanism_dossier,design_sections,reference_brief,narrative_plan,chapter_body}.py`、`src/python/core/longform_rounds.py`、`src/python/audit/{book_consistency,book_quality}.py`。
