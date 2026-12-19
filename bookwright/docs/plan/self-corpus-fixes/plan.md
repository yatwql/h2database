# 工具链自身语料自审缺陷整改（plan-121）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**工具链自身语料自审缺陷整改**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：待办**

## 现状

以 bookwright src/python 为语料时暴露：全包经 lib/root 连通塌缩为单章导致 crossrefs 失败；check_architecture 源名取 src 误报 src_*；test_report.py/audit/test_redundancy.py 被文件名误判测试；Unit api 24 条截断；__future__/root 外部依赖；Python 符号引用未校验。

## 动作

修复连通分量按章节预算/子聚类拆分并补多包>=2章保障；修正 source_names/自引用豁免；单元测试过滤以路径段为准；解除/提高 API 截断并校验数量；过滤 __future__、修正 root 包依赖与标签；补 Python 类/成员引用索引；补测试与基准复跑。

## 验收

工具链自身语料两次确定性基准 metrics 一致、≥2 章且 crossrefs/structure 通过、覆盖/得分/质量缺口记录；check_architecture 在自书下不误报；相关单测与门禁绿。

## 事实位

`docs/plan/self-corpus-fixes/`。
