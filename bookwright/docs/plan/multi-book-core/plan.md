# 多书核心选择与渠道接入实施计划

> **状态：进行中**——书籍发现/选择已集中到 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`，TUI 交互启动自绘选书屏（`app/book_picker.py`），Web 启动绑定书并保留页面书单；`launch.sh`/`bookctl` 回归薄转发。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**多书核心选择与渠道接入**的动作与验收。

---

## 1. 现状

书籍发现/选择已集中到 `core/book_choice.py`，`.active` 记录默认选择；CLI 无选择列书并提示 `--book`，TUI 交互启动自绘选书屏（`app/book_picker.py`），Web 启动绑定书并保留页面书单；`launch.sh`/`bookctl` 回归薄转发。

## 2. 动作

补齐 Web/CLI/TUI 三渠道切书与多书默认选择的端到端回归；确认 `.active` 失效/损坏时各渠道退化为列表错误而不崩；复核文档与手册与实现一致。

## 3. 验收

两书容器下：无参数 TUI 可选书进入并写入 `.active`；CLI `--book` 目录名/路径均可；Web 页面可切换两本书且操作互不串书；相关测试与门禁绿。
