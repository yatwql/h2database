# 生成块按章白名单 · 计划

> 状态：已完成（`docs/managements/plan.md` 的 plan-75）。

1. `book.toml [chapters]` 加按章的生成块白名单。
2. `ingest/factblocks.marker_mode` 只插白名单内的块；未声明时沿用全量并说明。
3. `--check-markers` 对附录不再建议 `packages`/`api`。
4. 用例：白名单生效、未声明回退、附录不插。
