# 三端统一进度与日志格式

> 状态：已完成。

1. 新建共享 `core/progress.py`，接管原 `app/tui_progress.py` 的格式化与完成折叠。
2. `core/actions.py` 对 build/deliver/print/deliver-all 输出统一格式化；TUI 改用共享流式进度。
3. 用例覆盖共享格式化与 TUI，文档登记 `progress.py`。
