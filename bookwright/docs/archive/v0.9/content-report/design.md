# 内建产物与手稿全维度分析报告

> 状态：待办。把「按产物列全维度表 + 按手稿列内容质量表 + 日志与其他发现」做成工具链脚本，输出结构化 Markdown/JSON，不再靠临时命令拼统计。入口必须同时接到 CLI、Web、TUI：CLI 可直接运行并输出报告，Web 提供页面/API 触发与查看，TUI 提供菜单触发出可上下滚动查看的完整报告（类似快照比对的报告查看器）。

数据来源统一复用现有读数：`state/artifacts.json`、`logs/bookwright.log`、`audit/health.py`、`audit/scorecard.py`、`audit/chapter_kpi.py`、`audit/book_quality.py`、`audit/prose_quality.py`、`audit/content_contract.py`、`audit/figures.py`、`audit/comprehension.py`、`audit/content_depth.py`、`audit/claims.py`、`audit/structure.py` 及产物验证脚本。
