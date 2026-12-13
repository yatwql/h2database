# 覆盖率机制 · 计划

**状态**：已完成 · 分母排除整段模块级 `main()` 与 `__main__` 守卫（`pyproject.toml` 的 `[tool.coverage.report] exclude_lines`）；判定只落在改动文件（`make.py cover --only <路径>`／`--changed`），量测仍是整条快档套件；这一步接在**推送**侧（`check_runner` 的 `cover-changed`），不进提交门禁；基线按门禁实际使用的快档重记，`note` 记下记录时的档位。

1. 列出当前读数（`make.py cover` 的逐文件行）。
2. 按文件补测或提取纯函数。
3. 重跑 `make.py cover`，确认该批文件转 PASS。
4. 把结论与读数写回 `docs/managements/plan.md` 的对应条目。

读数：分母由 30,703 条语句降到 27,895（`main()` 的壳退出分母），总覆盖率 96.09% → 96.21%；
30 个文件的逐文件读数上升，其中 4 个的缺口原本只在 `main()`／守卫里，现在满分（`renumber_figures`
92.3% → 100%、`figure_clusters` 98.1% → 100%、`pdf_toc_links` 98.9% → 100%、`pdf_from_html`
99.3% → 100%）。同时 `main()` 里被用例走到的那部分也退出分母，29 个文件的读数因此反向变小
（`comprehension` 94.2% → 89.3%），重记基线时一并写入。
