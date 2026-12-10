# ASCII 图的框线列对齐：读数与判据

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的读数出处；动作与验收见同目录的 `plan.md`

**实测**：`audit/readability.py` 的「墙体错列」读数读作 4488 行、917 个框、11 个文件
（`lib/boxgraph.wall_rows`：一个框的顶边定下两列，行内的墙必须站在同一列；CJK 按显示列记）。
其中 1738 行不含任何宽字符，是纯墙列偏移。

**为什么是这一项而不是 SVG 版式**：本书 `diagram_form = ascii`，交付 HTML 里 `<img>` 为 0，
字符画就是成品；错位在成品上直接可见。改 SVG 标签的那一项在 ascii 形态下不可见，因此排在 P4。

**判据**：按文件记录读数，只许降；`readability` 的 `BOX-DRAWING CLOSURE` 集合不变，
`diagrams`／`figure_members --wide --gate`／`content_contract`／`captions`／`fence_ids --check` 保持绿。
