# LLM 受控组装与槽位契约（plan-157）

> **状态：进行中**

## 现状

`analyze-llm` 生成的段落仍可整段套用模板槽位（受管标记、错误清理、脏页缓存），槽位无类型与 fact 校验，导致与源码分支/字段语义相反，盲评出现多处事实错句。

## 动作

定义段落槽位契约（动作/返回/清理/字段职责/主单元等）与 fact-id + 坐标绑定；LLM 只从允许的 `ChapterModel` facts 组装，槽位不匹配或引用不在事实图即拒收并回退确定性安全段；清理句仅 cleanup + error-return，字段职责由类型/注释白名单生成。

## 验收

负例先红后绿：help/void 分支、非 managed 字段、非 dirty-page 字段、无 cleanup 的错误分支均不得生成对应模板句；每段可追溯到 fact id 与坐标；试点章盲评无模板误套。

## 前置

`plan-156`。

## 事实位

`docs/plan/llm-controlled-assembly/`、`src/python/ingest/`。
