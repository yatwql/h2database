# 表格类图：实施计划

判据与约束见同目录 `design.md`。本章只管顺序、批量与验收。

## 顺序

1. 先量：逐章列出「图注下体是列对齐表格」的图，与「体是画」的分开（`_mdfigures.owned_fence` 的
   `table-figure` / 已配对两种状态可直接读出后者，前者需人工看一遍表头）。
2. 再转：单章一批，先 `ch6-3`（图 6-88、图 6-90 的表格部分已转，作为样本），再 `ch3` 与 `ch6-1`。
3. 最后补判据：`docs/manuals/how-to-write.md` 写一句「什么算表格图」，`figure_manifest` 的
   `table-figure` 进入统计口径。

## 每批的验收

- `editorial` 该章各元素不降（尤其 `term_pairs`），`tables`/`table_density` 按实际变化说明；
- `captions`、`figure_facts`、`audit_ascii`、`structure` 绿；
- `figure-manifest.json` 由 `diagram_assets.py --gate` 重生成，两次运行字节一致；
- `--regenerate` 不把已转的表格图改回围栏。

## 停止条件

某章的表格图转完后 `editorial` 出现下降且无法用正文补回时，停在该章，把原因写进本目录，
不要为了凑数把画也改成表格。
