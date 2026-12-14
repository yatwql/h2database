# 测试覆盖率

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：**覆盖率的读数与分解**——由 `make.py cover` 生成，只陈述当前这一次量测；
> 判据与级别见 `testplan.md`，实现结构见 `technical.md`。

数字来自那一次 `coverage run` 留下的数据文件，不是另一轮量测：报告与门禁读的是同一份证据。

## 1. 总览

| 指标 | 值 |
| --- | --- |
| 语句覆盖 | 28851 / 29712（96.4%） |
| 分支覆盖 | 10032 / 10628（94.4%） |
| 未覆盖 | 861 行、596 个分支 |
| 门禁阈值 | `90%`（分支口径）→ PASS |
| 满分文件 | 108 个 |

## 2. 按层

| 层 | 语句 | 覆盖 | 未覆盖 | 文件数 |
| --- | --- | --- | --- | --- |
| `other` | 1458 | 90.5% | 138 | 7 |
| `render` | 4065 | 94.6% | 220 | 29 |
| `core` | 2062 | 97.0% | 62 | 15 |
| `manuscript` | 3591 | 97.5% | 90 | 21 |
| `lib` | 6802 | 97.8% | 151 | 62 |
| `app` | 968 | 97.9% | 20 | 6 |
| `audit` | 8871 | 98.0% | 178 | 60 |
| `ingest` | 1895 | 99.9% | 2 | 18 |

## 3. 逐文件（未满 100%，最差在前）

| 文件 | 覆盖 | 语句 | 未覆盖行 |
| --- | --- | --- | --- |
| `src/python/make.py` | 70.1% | 374 | 306, 309, 315, 318, 320, 366, 367, 370 …（共 74 行） |
| `src/python/check_runner.py` | 79.6% | 339 | 353, 538, 539, 544, 545, 563, 564, 566 …（共 46 行） |
| `src/python/render/pdf_font_merge.py` | 81.6% | 364 | 236, 237, 238, 244, 245, 246, 261, 268 …（共 54 行） |
| `src/python/render/pdf_font_program.py` | 82.4% | 136 | 125, 126, 127, 162, 163, 164, 197, 203 …（共 21 行） |
| `src/python/render/pdf_font_map.py` | 83.6% | 198 | 72, 73, 75, 78, 156, 159, 160, 194 …（共 29 行） |
| `src/python/render/print_pdf.py` | 85.7% | 160 | 109, 110, 128, 129, 144, 145, 174, 197 …（共 17 行） |
| `src/python/audit/pdf_part_scale.py` | 86.0% | 243 | 122, 141, 142, 186, 189, 191, 246, 250 …（共 29 行） |
| `src/python/release.py` | 88.1% | 146 | 126, 187, 236, 237, 262, 263, 264, 265 …（共 16 行） |
| `src/python/lib/_paths.py` | 88.2% | 64 | 64, 78, 79, 80, 81, 82 |
| `src/python/render/pdf_shared_forms.py` | 88.5% | 153 | 72, 73, 81, 82, 83, 86, 87, 88 …（共 16 行） |
| `src/python/render/pdf_size.py` | 89.1% | 47 | 44, 45, 47, 58, 59 |
| `src/python/core/commit_domain.py` | 89.2% | 49 | 100, 101, 104, 105, 106 |
| `src/python/manuscript/split_long.py` | 89.3% | 91 | 71, 86, 87, 150, 154, 167, 170 |
| `src/python/audit/comprehension.py` | 89.3% | 60 | 89, 97, 101, 102 |
| `src/python/audit/content_depth.py` | 89.3% | 262 | 37, 38, 135, 182, 243, 244, 245, 246 …（共 22 行） |
| `src/python/core/scaffold.py` | 89.5% | 178 | 144, 145, 195, 196, 197, 198, 199, 212 …（共 16 行） |
| `src/python/audit/book_layout.py` | 90.0% | 48 | 48, 51, 52, 71 |
| `src/python/audit/order_dependence.py` | 90.0% | 182 | 122, 123, 151, 152, 169, 170, 171, 172 …（共 14 行） |
| `src/python/manuscript/rewrite.py` | 90.3% | 400 | 240, 241, 253, 450, 478, 479, 480, 481 …（共 27 行） |
| `src/python/audit/figure_facts.py` | 90.9% | 131 | 128, 129, 154, 157, 304, 308, 310, 313 …（共 9 行） |
| `src/python/manuscript/compare_prose.py` | 91.4% | 156 | 139, 243, 245, 260, 261, 275, 281, 283 …（共 11 行） |
| `src/python/lib/pdf_pages.py` | 91.9% | 68 | 59, 60, 61, 68, 69 |
| `src/python/lib/_archive.py` | 92.2% | 123 | 105, 106, 148, 166, 167, 185, 186, 202 …（共 10 行） |
| `src/python/render/pdf_font_plan.py` | 92.2% | 53 | 51, 93, 101 |
| `src/python/manuscript/repair_boxes.py` | 92.4% | 142 | 165, 167, 169, 173, 178, 189, 191, 296 …（共 9 行） |
| `src/python/lib/_mdfigures.py` | 92.6% | 390 | 134, 170, 179, 293, 453, 454, 455, 666 …（共 18 行） |
| `src/python/lib/_parallel.py` | 92.7% | 41 | 44, 45 |
| `src/python/render/inline_md.py` | 92.7% | 45 | 42, 43, 55 |
| `src/python/lib/figurenumbers.py` | 92.8% | 189 | 175, 189, 223, 226, 250, 301, 302, 303 …（共 12 行） |
| `src/python/core/docs_archive.py` | 93.3% | 291 | 198, 205, 299, 300, 416, 422, 423, 424 …（共 16 行） |
| `src/python/lib/_proc.py` | 93.3% | 26 | 84 |
| `src/python/manuscript/wrap_lines.py` | 93.3% | 77 | 61, 62, 146, 154 |
| `src/python/render/verify_pdf.py` | 93.6% | 431 | 213, 222, 223, 224, 225, 226, 227, 228 …（共 23 行） |
| `src/python/render/to_pdf.py` | 93.8% | 240 | 51, 52, 70, 86, 87, 183, 184, 296 …（共 11 行） |
| `src/python/audit/content_contract.py` | 94.0% | 271 | 78, 79, 135, 144, 148, 225, 251, 252 …（共 12 行） |
| `src/python/render/pdf_split.py` | 94.0% | 266 | 148, 149, 165, 166, 393, 480, 481, 486 …（共 11 行） |
| `src/python/manuscript/baselines.py` | 94.1% | 174 | 287, 364, 365, 366, 380, 381, 402, 489 …（共 12 行） |
| `src/python/lib/figurenames.py` | 94.3% | 84 | 89, 90, 181, 182, 198 |
| `src/python/core/snapshots.py` | 94.3% | 286 | 244, 362, 462, 471, 472, 517, 518, 522 …（共 15 行） |
| `src/python/manuscript/align_boxes.py` | 94.4% | 172 | 123, 125, 126, 127, 148, 152 |

共 113 个文件未满 100%，上表按覆盖升序列出前 40 个。

## 4. 与记录值（逐文件下限）

| 文件 | 本次 | 记录值 | 差 |
| --- | --- | --- | --- |
| `src/python/make.py` | 70.1% | 96.5% | -26.4pt |
| `src/python/check_runner.py` | 79.6% | 99.6% | -20.0pt |
| `src/python/audit/style_schema.py` | 97.6% | 100.0% | -2.4pt |
| `src/python/app/cli.py` | 97.7% | 100.0% | -2.3pt |
| `src/python/app/tui.py` | 96.3% | 98.3% | -2.0pt |
| `src/python/lib/_source_state.py` | 98.3% | 100.0% | -1.7pt |
| `src/python/manuscript/baselines.py` | 94.1% | 95.6% | -1.5pt |
| `src/python/audit/file_length.py` | 98.6% | 100.0% | -1.4pt |
| `src/python/app/web.py` | 99.1% | 100.0% | -0.9pt |
| `src/python/audit/stability.py` | 95.1% | 95.8% | -0.7pt |
| `src/python/render/pdf_split.py` | 94.0% | 94.3% | -0.3pt |
| `src/python/audit/editorial.py` | 99.0% | 99.0% | -0.0pt |
| `src/python/audit/index_xrefs.py` | 96.4% | 96.4% | -0.0pt |
| `src/python/audit/compare.py` | 98.0% | 98.0% | -0.0pt |
| `src/python/audit/placeholders.py` | 96.6% | 96.6% | -0.0pt |
| `src/python/manuscript/fence_ids.py` | 96.6% | 96.6% | -0.0pt |
| `src/python/manuscript/rewrite.py` | 90.3% | 90.3% | -0.0pt |
| `src/python/lib/_log.py` | 97.8% | 97.8% | -0.0pt |
| `src/python/render/pdf_font_program.py` | 82.4% | 82.4% | -0.0pt |
| `src/python/audit/content_contract.py` | 94.0% | 94.0% | -0.0pt |
| `src/python/manuscript/split_long.py` | 89.3% | 89.3% | -0.0pt |
| `src/python/audit/readability.py` | 97.9% | 97.9% | -0.0pt |
| `src/python/check_record.py` | 98.9% | 98.9% | -0.0pt |
| `src/python/render/pdf_font_merge.py` | 81.6% | 81.6% | -0.0pt |
| `src/python/lib/_paths.py` | 88.2% | 88.2% | -0.0pt |
| `src/python/audit/pdf_part_scale.py` | 86.0% | 86.0% | -0.0pt |
| `src/python/render/html_cache.py` | 96.5% | 96.5% | -0.0pt |
| `src/python/lib/figurenames.py` | 94.3% | 94.3% | -0.0pt |
| `src/python/audit/plan_coverage.py` | 97.5% | 97.5% | -0.0pt |
| `src/python/audit/asset_orphans.py` | 94.6% | 94.6% | -0.0pt |
| `src/python/audit/diagrams.py` | 98.8% | 98.8% | -0.0pt |
| `src/python/release.py` | 88.1% | 88.1% | -0.0pt |
| `src/python/render/to_html.py` | 95.2% | 95.2% | -0.0pt |
| `src/python/lib/_facts.py` | 97.9% | 97.9% | -0.0pt |
| `src/python/lib/fenceids.py` | 94.5% | 94.5% | -0.0pt |
| `src/python/lib/_stages.py` | 94.8% | 94.8% | -0.0pt |
| `src/python/render/pdf_font_map.py` | 83.6% | 83.6% | -0.0pt |
| `src/python/lib/_bookdecl.py` | 97.8% | 97.8% | -0.0pt |
| `src/python/audit/figure_members.py` | 95.4% | 95.4% | -0.0pt |
| `src/python/lib/figurenumbers.py` | 92.8% | 92.8% | -0.0pt |
| `src/python/manuscript/repair_boxes.py` | 92.4% | 92.4% | -0.0pt |
| `src/python/core/actions.py` | 98.5% | 98.5% | -0.0pt |
| `src/python/render/epubcheck.py` | 95.4% | 95.4% | -0.0pt |
| `src/python/lib/_config.py` | 99.4% | 99.4% | -0.0pt |
| `src/python/audit/comprehension.py` | 89.3% | 89.3% | -0.0pt |
| `src/python/lib/write_checks.py` | 99.0% | 99.0% | -0.0pt |
| `src/python/audit/doc_archive.py` | 97.0% | 97.0% | -0.0pt |
| `src/python/audit/captions.py` | 99.3% | 99.3% | -0.0pt |
| `src/python/audit/test_redundancy.py` | 97.5% | 97.5% | -0.0pt |
| `src/python/core/draft_paragraph.py` | 96.2% | 96.2% | -0.0pt |
| `src/python/render/pdf_size.py` | 89.1% | 89.1% | -0.0pt |
| `src/python/audit/unfenced_samples.py` | 98.6% | 98.6% | -0.0pt |
| `src/python/lib/pdf_pages.py` | 91.9% | 91.9% | -0.0pt |
| `src/python/lib/reader.py` | 98.8% | 98.8% | -0.0pt |
| `src/python/audit/version_consistency.py` | 99.5% | 99.5% | -0.0pt |
| `src/python/lib/_llm.py` | 99.5% | 99.5% | -0.0pt |

## 5. 测试侧（套件分布）

| 维度 | 分布 |
| --- | --- |
| 按层 | app 10、audit 87、core 15、infra 51、ingest 13、lib 40、manuscript 33、pipeline 3、render 48 |
| 按档 | fast 292、slow 8 |

覆盖率只说「跑到的代码有多少被执行」，不说「该判的有没有判」：后者在 `testplan.md` 的门禁表里。
