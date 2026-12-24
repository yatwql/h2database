# 测试覆盖率

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**覆盖率的读数与分解**——由 `make.py cover` 生成，只陈述当前这一次量测；
> 判据与级别见 `testplan.md`，实现结构见 `technical.md`。

数字来自那一次 `coverage run` 留下的数据文件，不是另一轮量测：报告与门禁读的是同一份证据。

## 1. 总览

| 指标 | 值 |
| --- | --- |
| 语句覆盖 | 28043 / 35213（75.2%） |
| 分支覆盖 | 8254 / 13024（63.4%） |
| 未覆盖 | 7170 行、4770 个分支 |
| 门禁阈值 | `88%`（分支口径）→ FAIL |
| 满分文件 | 163 个 |

## 2. 按层

| 层 | 语句 | 覆盖 | 未覆盖 | 文件数 |
| --- | --- | --- | --- | --- |
| `ingest` | 4540 | 34.4% | 2978 | 18 |
| `lib` | 8063 | 74.2% | 2079 | 65 |
| `app` | 1029 | 77.0% | 237 | 6 |
| `core` | 2594 | 81.0% | 493 | 21 |
| `audit` | 9797 | 89.3% | 1048 | 62 |
| `other` | 1612 | 90.8% | 149 | 8 |
| `manuscript` | 3588 | 97.3% | 97 | 21 |
| `render` | 3990 | 97.8% | 89 | 29 |

## 3. 逐文件（未满 100%，最差在前）

| 文件 | 覆盖 | 语句 | 未覆盖行 |
| --- | --- | --- | --- |
| `src/python/ingest/languages/rust.py` | 1.4% | 602 | 17, 28, 37, 72, 73, 74, 75, 76 …（共 589 行） |
| `src/python/ingest/languages/go.py` | 3.1% | 588 | 24, 25, 32, 33, 47, 56, 78, 107 …（共 561 行） |
| `src/python/lib/_llm_prompts.py` | 3.6% | 22 | 195, 202, 204, 205, 206, 207, 208, 209 …（共 21 行） |
| `src/python/lib/_llm_contract.py` | 9.2% | 489 | 29, 32, 44, 47, 51, 54, 57, 59 …（共 428 行） |
| `src/python/ingest/languages/python.py` | 12.9% | 300 | 8, 12, 18, 37, 54, 55, 69, 86 …（共 250 行） |
| `src/python/lib/_excerpt.py` | 13.4% | 170 | 37, 49, 50, 52, 53, 54, 57, 70 …（共 140 行） |
| `src/python/ingest/outline.py` | 15.4% | 351 | 30, 33, 35, 38, 40, 43, 75, 88 …（共 286 行） |
| `src/python/ingest/lead_sections.py` | 21.6% | 152 | 17, 19, 20, 28, 29, 34, 37, 66 …（共 109 行） |
| `src/python/ingest/languages/c.py` | 24.0% | 276 | 22, 37, 39, 53, 56, 68, 69, 71 …（共 191 行） |
| `src/python/ingest/languages/_base.py` | 24.7% | 271 | 30, 33, 39, 53, 68, 72, 82, 83 …（共 188 行） |
| `src/python/ingest/api_sections.py` | 25.7% | 253 | 14, 17, 31, 33, 34, 44, 46, 50 …（共 172 行） |
| `src/python/ingest/languages/kotlin.py` | 28.4% | 105 | 22, 23, 36, 43, 54, 55, 95, 96 …（共 70 行） |
| `src/python/lib/_sentences.py` | 28.4% | 63 | 24, 27, 35, 36, 52, 59, 67, 68 …（共 40 行） |
| `src/python/audit/book_quality.py` | 30.1% | 417 | 43, 44, 63, 65, 68, 69, 70, 71 …（共 264 行） |
| `src/python/render/merge.py` | 30.2% | 96 | 17, 23, 28, 29, 30, 35, 43, 48 …（共 63 行） |
| `src/python/lib/_books.py` | 31.0% | 80 | 40, 41, 50, 60, 61, 64, 73, 77 …（共 49 行） |
| `src/python/core/scaffold.py` | 31.2% | 287 | 26, 28, 30, 32, 33, 39, 42, 44 …（共 186 行） |
| `src/python/lib/_mdfigures.py` | 34.3% | 386 | 47, 68, 73, 74, 81, 83, 89, 92 …（共 215 行） |
| `src/python/lib/_llm.py` | 35.4% | 505 | 30, 32, 49, 53, 63, 66, 71, 73 …（共 291 行） |
| `src/python/ingest/languages/java.py` | 36.4% | 441 | 11, 36, 47, 48, 57, 58, 65, 66 …（共 227 行） |
| `src/python/lib/pdf_layout.py` | 41.2% | 147 | 27, 29, 31, 34, 37, 43, 46, 52 …（共 76 行） |
| `src/python/lib/_mdutil.py` | 43.3% | 420 | 164, 167, 174, 177, 178, 184, 187, 194 …（共 198 行） |
| `src/python/ingest/risk_sections.py` | 43.5% | 161 | 42, 65, 72, 73, 75, 76, 77, 100 …（共 74 行） |
| `src/python/audit/style_schema.py` | 45.4% | 174 | 124, 125, 127, 140, 142, 143, 152, 154 …（共 71 行） |
| `src/python/ingest/digest.py` | 47.1% | 118 | 29, 31, 34, 36, 37, 41, 43, 44 …（共 49 行） |
| `src/python/lib/_config_load.py` | 47.2% | 119 | 87, 91, 92, 94, 95, 97, 99, 100 …（共 54 行） |
| `src/python/ingest/chapter_body.py` | 48.2% | 364 | 52, 54, 57, 59, 60, 62, 64, 65 …（共 158 行） |
| `src/python/manuscript/baselines.py` | 48.3% | 174 | 144, 149, 155, 156, 157, 180, 182, 184 …（共 66 行） |
| `src/python/lib/_config.py` | 48.4% | 446 | 29, 62, 79, 86, 98, 99, 101, 102 …（共 195 行） |
| `src/python/core/actions.py` | 48.9% | 477 | 26, 37, 43, 46, 100, 101, 136, 137 …（共 200 行） |
| `src/python/lib/_entries.py` | 50.0% | 4 | 83, 103 |
| `src/python/lib/figurequality.py` | 51.5% | 375 | 374, 379, 384, 385, 386, 387, 388, 389 …（共 180 行） |
| `src/python/manuscript/wrap_lines.py` | 51.9% | 76 | 30, 32, 37, 41, 49, 51, 53, 63 …（共 25 行） |
| `src/python/lib/_baseline.py` | 52.4% | 96 | 77, 91, 94, 102, 104, 105, 108, 134 …（共 36 行） |
| `src/python/lib/_facts.py` | 52.6% | 77 | 28, 33, 35, 79, 80, 82, 83, 84 …（共 28 行） |
| `src/python/audit/source_refs.py` | 52.6% | 503 | 29, 31, 37, 40, 42, 45, 47, 50 …（共 184 行） |
| `src/python/lib/_bookdecl.py` | 53.8% | 67 | 76, 77, 78, 79, 80, 94, 95, 97 …（共 24 行） |
| `src/python/audit/content_depth.py` | 54.8% | 270 | 85, 86, 87, 88, 89, 91, 97, 112 …（共 80 行） |
| `src/python/app/tui.py` | 54.9% | 536 | 44, 46, 48, 50, 125, 146, 149, 165 …（共 157 行） |
| `src/python/audit/script_contract.py` | 55.6% | 47 | 124, 127, 128, 129, 138, 144, 145, 160 …（共 13 行） |

共 70 个文件未满 100%，上表按覆盖升序列出前 40 个。

## 4. 与记录值（逐文件下限）

这本书还没有记录逐文件下限。

## 5. 测试侧（套件分布）

| 维度 | 分布 |
| --- | --- |
| 按层 | app 11、audit 97、core 26、infra 58、ingest 31、lib 50、manuscript 32、pipeline 3、render 48 |
| 按档 | fast 348、slow 8 |

覆盖率只说「跑到的代码有多少被执行」，不说「该判的有没有判」：后者在 `testplan.md` 的门禁表里。
