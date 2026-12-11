# ASCII 框线列对齐：判据与批法

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的动作与验收；读数与判据见同目录的 `design.md`，台账条目是 `plan-54`

## 现状

`readability` 的「墙体错列」读数 0 行。ascii 形态下字符画就是成品，所以这个读数由每文件棘轮
守住（只许降），任何一张新图上涨即判红。

## 批法

歪掉的框按章收口，一章一轮：

1. 取该章读数：错位行按围栏列出，每行给出它所属框的顶边列与当前墙列。
2. 整框重排：以顶边定列，重算框内每行的显示宽度（CJK 记 2），墙回到顶边两列。
   `manuscript/repair_boxes.py` 只处理歪边（底边与顶边不同列），列对齐要整框重排。
3. 改完重盖章：`manuscript/fence_ids.py --write --chapter <文件>`（内容变了，id 会变）。
4. 记录：该章读数写进 `books/<书标识>/baselines/readability.json`，只许降。

## 验收

- 逐章「墙体错列」行数只降不升（按文件棘轮）
- `readability` 的 `BOX-DRAWING CLOSURE` 集合不变
- `diagrams`、`figure_members --wide --gate`、`content_contract`、`captions`、`fence_ids --check` 保持绿
- 图的语义、图注、`源：`／`省略：` 行不动
