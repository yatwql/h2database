# 测试与生产隔离的判据：实施计划

> **状态：未开始**
>
> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.3

---

## 1. 前提

- `audit/_fsutil` 的 `BOOK_TEST_GUARD` 已覆盖 `data/manuscript`、`data/baselines`、`data/state`、`logs`、`dist`。
- `src/test/conftest.py` 是所有 pytest 启动路径的必经点（`make.py test`、`check_runner`、裸 `pytest`）。
- 本书产物写在 `books/dist/`，日志写在 `books/logs/`，两者都在 `excluded_dirs()` 里。

## 2. 阶段

### 阶段 1：会话钩子

1. `conftest.py` 记两份清单（`logs/`、`dist/` 的 `路径 → (大小, mtime)`），放在模块级变量里。
2. 会话结束时比对，把差异写进 `pytest_sessionfinish` 的报告；有差异则 `session.exitstatus = 1`。

### 阶段 2：能红的用例

1. `src/test/test_isolation.py` 增一例：在会话清单上模拟一次写入，断言比对函数报出该文件。
2. 一例对照：不改动时比对为空。

## 3. 通过条件

- 跑一遍 `make.py test`：`books/logs` 与 `books/dist` 的清单前后一致，退出码 0。
- 故意在某个用例里写一行到 `books/logs/`：该次运行退出码 1，并指名那个文件。
- 判据本身有能红的用例；`make.py check` 全绿。
