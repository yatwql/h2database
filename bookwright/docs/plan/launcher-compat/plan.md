# 启动器与渠道使用习惯兼容实施计划

> **状态：进行中**——已落地：Windows 缺 `.venv` 时启动器回退系统 `python`（保留 `.venv` 优先与 `PYTHON` 覆盖）；TUI 选书屏、CLI `--book` 列表提示、Web 页面书单与核心 `book_choice` 已接入；仍开：核对其余 `.sh`/`.ps1` 包装回退与契约测试，确认单书场景命令零变化，补 Windows 启动冒烟。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**启动器与渠道使用习惯兼容**的动作与验收。

---

## 1. 现状

Windows 缺 `.venv\Scripts\python.exe` 时 `_python.ps1` 原先直接报错退出；已改为回退 PATH 上的 `python` 并给提示。多书选择屏、CLI 列表提示、Web 书单由核心 `book_choice` 提供。

## 2. 动作

核对 `launch.ps1`/`launch.sh`/`bookctl`/`check` 等包装的回退规则与用户既有命令习惯；单书容器保持零交互直启；补 Windows 启动冒烟与脚本契约测试。

## 3. 验收

已有单书 checkout 的 `launch`/`bookctl` 命令无需改参数即可运行；缺 venv 时有可用解释器即能启动并提示；多书时只在需要选择处提示，不产生 traceback。
