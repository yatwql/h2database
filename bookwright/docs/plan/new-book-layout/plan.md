# 新建书籍标准结构与源路径实施计划

> **状态：进行中**——容器新书落在书库同级 `books/<目录名>/`，标准目录 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 与完整 `[paths]` 模板已落地；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main`；失败清理半成品；无源树书 UI 摘要降级。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**新建书籍标准结构与源路径**的动作与验收。

---

## 1. 现状

容器新书落在书库同级 `books/<目录名>/`，标准目录 `meta/manuscript/baselines/state/tmp/cache/dist/srcref` 与完整 `[paths]` 模板已落地；TUI 询问书名/目录名/必填编程语言/源码；克隆来源回填 `src_main`；失败清理半成品；无源树书 UI 摘要降级。

## 2. 动作

补全新书创建后的端到端验证（创建→克隆→切换→打开 TUI/CLI→analyze/check 初态）；复核不同语言选择写入与模板一致性；梳理旧书迁移与清理规则。

## 3. 验收

新建书目录结构与 `paths` 符合 folder.md 容器标准；克隆/失败路径均有回归；新书可直接被三渠道识别并打开，不产生残留目录。
