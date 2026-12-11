# 表格类图：判据与验收

判据与约束见同目录的 `design.md`，状态清单也在那里。

## 判据的归属

`docs/manuals/how-to-write.md` 写一句「什么算表格图」；`_mdfigures.owned_fence` 给出状态，
`figure-manifest.json` 的 `table-figure` 进统计口径，`--decide` / `--gaps` / `--audit` 同源。

## 验收

- `editorial` 各元素不降（尤其 `term_pairs`），`tables`/`table_density` 按实际变化说明；
- `captions`、`figure_facts`、`audit_ascii`、`structure` 绿；
- `figure-manifest.json` 由 `diagram_assets.py --gate` 重生成，两次运行字节一致；
- `--regenerate` 不把表格图改回围栏。

## 停止条件

某章的表格图转换后 `editorial` 出现下降且无法用正文补回时，停在该章，把原因写进本目录，
不要为了凑数把画也改成表格。
