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

## 「字比框宽」的逐条批法

真实标识符/API 名不缩写，加宽该框顶边；纯散文措辞可缩词。

| 文件/围栏 | 放不下的内容 | 需要 vs 可用 | 批法 |
| --- | --- | --- | --- |
| ch3 L390 | `setAutoCommit`；`创建 Transaction` | 13 vs 12；17 vs 12 | 加宽该框 +1／+5 |
| ch3 L1011 | `11-30` | 5 vs 4 | 加宽 +1 |
| ch3 L1091 | `(commit 1)`；`写入变更到 Chunk`；`定期 Checkpoint` | 10 vs 9；16 vs 14；19 vs 14 | 前两条加宽；第三条缩为「定期 CKPT」 |
| ch3 L1267 | `COMMITTED` | 9 vs 8 | 加宽 +1 |
| ch3 L1456 | `Leaf A`…`Leaf D` | 6 vs 5 | 加宽 +1 |
| ch3 L1505 | `rec2[12,10]` 等坐标 | 11 vs 9 | 加宽 +2 |
| ch3 L2259 | `Functions`；`调整语法解析路径` | 9 vs 8；16 vs 14 | 前者加宽 +1；后者缩为「调整解析路径」 |
| ch3 L2370 | `result` | 6 vs 5 | 加宽 +1 |
| ch6-1 L1986 | `committedValue (已提交)` | 24 vs 21 | 去括号注 `(已提交)`，省 6 格 |
| ch6-1 L2727 | `SERIALI`／`READ` 等 | 8 vs 7 | 加宽 +1 |
| ch6-1 L3096 | `currentValue (最新)` | 21 vs 21 边界 | 写成 `currentValue(最新)` |

多栏图（ch3 L390、L2259）加宽会牵动同排邻框，要整排一起调。
