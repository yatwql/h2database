# 覆盖率欠账 · 计划

**状态**：已完成 · 18 个低于门槛的文件全部到线（除 `fence_ids` 96.6%、`pdf_part_scale` 86.0% 按已登记基线各自棘轮外，其余快档读数 ≥ 90%）；门禁读的是 `make.py cover` 默认那一档——`tier_fast`，基线也按这一档记。

1. 列出当前读数（`make.py cover` 的逐文件行）。
2. 按文件补测或提取纯函数。
3. 重跑 `make.py cover`，确认该批文件转 PASS。
4. 把结论与读数写回 `docs/managements/plan.md` 的对应条目。
