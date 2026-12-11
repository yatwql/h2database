# ASCII 图的框线列对齐：读数与判据

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的读数出处；动作与验收见同目录的 `plan.md`

**实测**：`audit/readability.py` 的「墙体错列」读数为 0 行、0 个文件
（`lib/boxgraph.wall_rows`：一个框的顶边定下两列，行内的墙必须站在同一列；CJK 按显示列记）。

**为什么是这一项而不是 SVG 版式**：本书 `diagram_form = ascii`，交付 HTML 里 `<img>` 为 0，
字符画就是成品；错位在成品上直接可见。改 SVG 标签的那一项在 ascii 形态下不可见，因此排在 P4。

**判据**：按文件记录读数，只许降；`readability` 的 `BOX-DRAWING CLOSURE` 集合不变，
`diagrams`／`figure_members --wide --gate`／`content_contract`／`captions`／`fence_ids --check` 保持绿。

## 「字比框宽」的批法

真实标识符/API 名不缩写，加宽该框顶边；纯散文措辞可缩词。两种处置都只动框线与措辞，
图的语义、图注与 `源：`／`省略：` 行不动。

| 情形 | 处置 | 例 |
| --- | --- | --- |
| 窄一到两列 | 顶边加宽相应列数 | `setAutoCommit` 需 13 列、框给 12 → 加宽 +1 |
| 宽出四五列 | 加宽，或把散文措辞缩成同义短词 | `定期 Checkpoint` 需 19 列、框给 14 → 缩为「定期 CKPT」 |
| 可省的括号注、单位 | 省掉换列宽 | `committedValue (已提交)` 去括号注省 6 格 |
| 多栏图 | 整排一起调 | 加宽牵动同排邻框，只改一个框会把邻框挤歪 |
