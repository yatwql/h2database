# 测试覆盖率

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**覆盖率的读数与分解**——由 `make.py cover` 生成，只陈述当前这一次量测；
> 判据与级别见 `testplan.md`，实现结构见 `technical.md`。

数字来自那一次 `coverage run` 留下的数据文件，不是另一轮量测：报告与门禁读的是同一份证据。

## 1. 总览

| 指标 | 值 |
| --- | --- |
| 语句覆盖 | 29919 / 31138（94.7%） |
| 分支覆盖 | 10059 / 11056（91.0%） |
| 未覆盖 | 1219 行、997 个分支 |
| 门禁阈值 | `100%`（分支口径）→ FAIL |
| 满分文件 | 210 个 |

## 2. 按层

| 层 | 语句 | 覆盖 | 未覆盖 | 文件数 |
| --- | --- | --- | --- | --- |
| `ingest` | 2129 | 82.9% | 365 | 18 |
| `app` | 986 | 88.3% | 115 | 6 |
| `core` | 2482 | 90.6% | 233 | 21 |
| `lib` | 7062 | 96.3% | 258 | 65 |
| `other` | 1612 | 97.0% | 49 | 8 |
| `audit` | 9335 | 97.9% | 198 | 62 |
| `render` | 3949 | 100.0% | 1 | 29 |
| `manuscript` | 3583 | 100.0% | 0 | 21 |

## 3. 逐文件（未满 100%，最差在前）

| 文件 | 覆盖 | 语句 | 未覆盖行 |
| --- | --- | --- | --- |
| `src/python/lib/_books.py` | 34.8% | 73 | 40, 41, 50, 60, 61, 64, 73, 77 …（共 42 行） |
| `src/python/ingest/languages/python.py` | 35.7% | 110 | 8, 11, 15, 18, 37, 42, 54, 55 …（共 61 行） |
| `src/python/core/scaffold.py` | 37.8% | 230 | 26, 28, 30, 152, 153, 155, 157, 158 …（共 127 行） |
| `src/python/ingest/languages/kotlin.py` | 39.2% | 75 | 36, 54, 55, 78, 90, 91, 92, 95 …（共 40 行） |
| `src/python/ingest/languages/rust.py` | 39.8% | 82 | 18, 24, 28, 37, 57, 59, 73, 74 …（共 45 行） |
| `src/python/ingest/languages/go.py` | 44.4% | 79 | 19, 20, 22, 24, 25, 33, 36, 47 …（共 39 行） |
| `src/python/ingest/languages/c.py` | 47.3% | 132 | 28, 31, 32, 53, 54, 56, 68, 69 …（共 53 行） |
| `src/python/ingest/languages/java.py` | 51.7% | 313 | 11, 34, 45, 55, 58, 60, 62, 66 …（共 114 行） |
| `src/python/lib/_config_load.py` | 54.4% | 107 | 87, 91, 92, 94, 95, 97, 99, 100 …（共 40 行） |
| `src/python/lib/_config.py` | 60.5% | 433 | 29, 59, 62, 67, 76, 84, 85, 98 …（共 132 行） |
| `src/python/audit/check_architecture.py` | 61.8% | 502 | 256, 257, 259, 261, 264, 266, 269, 277 …（共 123 行） |
| `src/python/core/actions.py` | 68.1% | 438 | 340, 347, 350, 351, 359, 360, 381, 382 …（共 105 行） |
| `src/python/audit/doc_drift.py` | 69.8% | 421 | 206, 213, 214, 226, 227, 229, 235, 242 …（共 67 行） |
| `src/python/app/web.py` | 70.5% | 198 | 268, 274, 279, 280, 294, 296, 307, 314 …（共 31 行） |
| `src/python/lib/_book_versions.py` | 72.2% | 110 | 123, 125, 127, 128, 129, 138, 139, 140 …（共 34 行） |
| `src/python/lib/_changes.py` | 76.0% | 42 | 92, 94, 95, 96, 97, 98, 99, 100 …（共 10 行） |
| `src/python/check_runner.py` | 78.9% | 363 | 481, 482, 486, 487, 490, 491, 496, 497 …（共 49 行） |
| `src/python/app/tui.py` | 82.1% | 523 | 713, 725, 733, 734, 736, 737, 738, 739 …（共 84 行） |
| `src/python/ingest/languages/_base.py` | 83.1% | 120 | 229, 230, 248, 252, 253, 254, 271, 273 …（共 13 行） |
| `src/python/audit/file_length.py` | 84.6% | 111 | 212, 222, 229, 253, 263, 286, 287, 291 |
| `src/python/ingest/outline.py` | 90.7% | 42 |  |
| `src/python/core/settings.py` | 99.6% | 203 | 322 |
| `src/python/render/to_html.py` | 99.6% | 400 | 951 |

共 23 个文件未满 100%，上表按覆盖升序列出前 40 个。

## 4. 与记录值（逐文件下限）

| 文件 | 本次 | 记录值 | 差 |
| --- | --- | --- | --- |
| `src/python/lib/_books.py` | 34.8% | 100.0% | -65.2pt |
| `src/python/ingest/languages/python.py` | 35.7% | 100.0% | -64.3pt |
| `src/python/core/scaffold.py` | 37.8% | 100.0% | -62.2pt |
| `src/python/ingest/languages/kotlin.py` | 39.2% | 100.0% | -60.8pt |
| `src/python/ingest/languages/rust.py` | 39.8% | 100.0% | -60.2pt |
| `src/python/ingest/languages/go.py` | 44.4% | 100.0% | -55.6pt |
| `src/python/ingest/languages/c.py` | 47.3% | 100.0% | -52.7pt |
| `src/python/ingest/languages/java.py` | 51.7% | 100.0% | -48.3pt |
| `src/python/lib/_config_load.py` | 54.4% | 100.0% | -45.6pt |
| `src/python/lib/_config.py` | 60.5% | 100.0% | -39.5pt |
| `src/python/audit/check_architecture.py` | 61.8% | 100.0% | -38.2pt |
| `src/python/core/actions.py` | 68.1% | 100.0% | -31.9pt |
| `src/python/audit/doc_drift.py` | 69.8% | 100.0% | -30.2pt |
| `src/python/app/web.py` | 70.5% | 100.0% | -29.5pt |
| `src/python/lib/_book_versions.py` | 72.2% | 100.0% | -27.8pt |
| `src/python/lib/_changes.py` | 76.0% | 100.0% | -24.0pt |
| `src/python/check_runner.py` | 78.9% | 100.0% | -21.1pt |
| `src/python/app/tui.py` | 82.1% | 100.0% | -17.9pt |
| `src/python/ingest/languages/_base.py` | 83.1% | 100.0% | -16.9pt |
| `src/python/audit/file_length.py` | 84.6% | 100.0% | -15.4pt |
| `src/python/ingest/outline.py` | 90.7% | 100.0% | -9.3pt |
| `src/python/core/settings.py` | 99.6% | 100.0% | -0.4pt |
| `src/python/render/to_html.py` | 99.6% | 100.0% | -0.4pt |

## 5. 测试侧（套件分布）

| 维度 | 分布 |
| --- | --- |
| 按层 | app 11、audit 89、core 18、infra 54、ingest 12、lib 43、manuscript 32、pipeline 3、render 48 |
| 按档 | fast 302、slow 8 |

覆盖率只说「跑到的代码有多少被执行」，不说「该判的有没有判」：后者在 `testplan.md` 的门禁表里。
