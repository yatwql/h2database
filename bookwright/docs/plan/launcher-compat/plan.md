# 启动器与渠道使用习惯兼容实施计划

> **状态：已完成**
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**启动器与渠道使用习惯兼容**的动作与验收。

---

## 1. 现状

`_python.sh`/`_python.ps1` 使用同一解释器规则：`PYTHON` 覆盖 → `.venv` 优先 → 自动 bootstrap → 带提示回落到 PATH 解释器；`launch`/`bookctl`/`check` 等 `.sh`/`.ps1` 包装均引用该规则并透传参数与退出码。多书选择屏、CLI 列表提示、Web 书单由核心 `book_choice` 提供：单书免参数直启，多书仅在无选择时提示，非交互渠道列书目并以退出码 2 结束、不打印 traceback。启动与契约测试覆盖缺 venv 提示、多书选择与 Windows `.ps1` 静态/模拟契约。`plan-153` M4 已完成新书脚手架与启动入口复验；修复隔离嵌套树下 `cleanup_stale()` 误删外层 `book-*-content.yml` 的问题并补回归。

## 2. 动作

核对 `launch.ps1`/`launch.sh`/`bookctl`/`check` 等包装的回退规则与用户既有命令习惯；单书容器保持零交互直启；补 Windows 启动冒烟与脚本契约测试。

## 3. 验收

已有单书 checkout 的 `launch`/`bookctl` 命令无需改参数即可运行；缺 venv 时有可用解释器即能启动并提示；多书时只在需要选择处提示，不产生 traceback。
