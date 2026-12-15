# 内建产物与手稿全维度分析报告

> 状态：待办。台账见 `docs/managements/plan.md`。

1. 新增 `audit/content_report.py`（或等价入口），输出产物维度表、手稿逐章质量表、日志/产物验证摘要与其他发现，支持 `--json`。
2. 在 `core/actions.py` 暴露动作，接到 CLI 命令、Web 页面/API 与 TUI 质量屏；TUI 报告复用可上下滚动的查看器展示完整报告。
2. 用例覆盖数据读取与表格渲染；文档与 `folder.md` 登记。
