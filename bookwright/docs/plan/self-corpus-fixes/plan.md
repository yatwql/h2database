# plan-121：工具链自身语料自审缺陷整改

> **状态：进行中**——自书语料暴露的解析、依赖、API 截断与一致性缺陷已修复；`book_consistency` violations=0；仍开：两次自书基准复核与全量离线门禁收口。
>
> 版本：v0.10-dev
> 定位：以工具链 `src/python` 为语料，校验通用成书能力与门禁。

## 当前能力

- 连通分量按章节预算/子聚类拆分并保障多包 ≥2 章；`source_names` 自引用与 `src` 布局前缀豁免、绝对/克隆根解析；测试过滤按路径段。
- Unit API 截断解除并校验计数；`__future__` 与根/同包模块内部依赖解析；Python 类/成员引用索引；`excerpt` 换行修复。
- `book_consistency` 三个工具链缺陷与 `content_depth.owner_map`/`_prereq.owners_from` 同源已修复；`rf-436` 摘要括号截断修复，自书 `book_consistency` violations=0。

## 验收

自书两次确定性基准 metrics 一致、≥2 章且 crossrefs 通过；`book_consistency` 通过；覆盖/得分/质量缺口完整记录；`check_architecture` 自书零误报；相关单测与门禁绿。

## 前置

无。

## 事实位

`docs/plan/self-corpus-fixes/`。
