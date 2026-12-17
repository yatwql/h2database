# 全维度分析报告与快照比对共用维度层

> 状态：已完成。台账见 `docs/managements/plan.md` 的 plan-85 与 `review-findings.md` 的 rf-392。

## 问题

产物与手稿的分析有两个消费者：**快照比对**（`audit/compare.py` → `lib/metrics.py`）
与**全维度分析报告**（`audit/content_report.py`）。前者已按维度逐键比对，后者只数了文件
大小、行数与少量计数——同一批读数被重新实现一遍，且报告缺字体、版式、文字密度、图注与
图例、显示情况。两套实现一旦漂移，同一次构建在快照与报告里会给出不同的数。

## 设计

**一个维度层，两个消费者。**

- `lib/metrics.py` 是维度的事实源：`manuscript()` 测手稿文件（结构、句长、图注长度带/
  前置动词/图片形态、坐标、密度），`pdf()`/`html()`/`epub()`/`markdown()` 测产物
  （页数、字体、版式、文本层、图片、链接、表格），`artifact()` 按扩展名分派。
- `lib/pdf_fonts.py` 是字体字典的唯一读取方：字体族、嵌入标识、Type3 字形；`metrics`
  与交付判据 `render/verify_pdf.py` 都经它读。
- `audit/content_report.py` 只做聚合与呈现：从 `metrics` 取数，补充跨文件的汇总
  （图注状态、发现、建议）与 Markdown/JSON 两种形状，不再自己解析 PDF/HTML/EPUB。
- 消费者：CLI（`bookctl content-report`）、Web（`/api/reports/content`）、TUI（质量屏
  第 5 项）、Agent（`content_report.py --json`）读同一份结构；快照比对的维度因此与报告
  一一对应，差异只在于比对的是两个时点还是当前时点。

## 验收

- 报告的所有读数都能在 `lib/metrics.py` 的键上找到来源，报告模块里不再有 PDF/HTML/EPUB
  的解析代码。
- 快照比对与内容报告对同一份手稿/产物给出相同数值。
- 图注与图例维度进入 `metrics.manuscript()`：条数、长度带、前置动词、图片行与 ASCII 标记，
  因此快照比对也能报告图注退化。
- 字体读取只有一处；`verify_pdf` 与报告同时使用。
