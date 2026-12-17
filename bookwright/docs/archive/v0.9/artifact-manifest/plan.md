# 交付记录的位置 · 计划

**状态**：已完成 · 记录写进 `state/artifacts.json`，「还没交付过」只看 `delivered()`；`folder.md` 与模块 docstring 同步，用例新增一条钉住「记录活过清空的 dist」，其余谓词用例各补一份 `dist/` 里的产物。

1. `render/artifact_manifest.py` 的 `manifest_path()` 改走 `_config.state_path("artifacts.json")`。
2. `problems()` 的「还没交付过」判据改为只看 `delivered()`：dist 为空就是没有产物可判。
3. 模块 docstring 与诊断文案里的 `dist/` 改指向新位置；`folder.md` 的该行同步。
4. 补一条用例：dist 为空但 `state/` 有记录时报「无问题」。
5. 跑 `make.py check` 的 `artifact_freshness`，跑 `make.py deliver` 确认 `dist/` 除工具可用时的 `epubcheck.json` 外只剩五份产物。
