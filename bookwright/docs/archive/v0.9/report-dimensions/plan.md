# 全维度分析报告与快照比对共用维度层

> 状态：已完成。台账见 `docs/managements/plan.md` 的 plan-85。

1. 维度下沉：`lib/metrics.py` 扩为唯一维度源，补图注长度带、前置动词、图片行/ASCII 标记；
   产物侧字体、版式、文本层、图片、链接、表格沿用已有键。
2. 字体读取收敛：新增 `lib/pdf_fonts.py`，`metrics` 与 `render/verify_pdf.py` 都从这里读
   字体族、嵌入与 Type3；删除两处重复解析。
3. 报告改为聚合层：`audit/content_report.py` 从 `metrics` 取数，输出总览、产物总览/详情、
   逐章手稿质量、图注与图例、日志与发现；CLI/Web/TUI/Agent 共用 Markdown/JSON。
4. 用例：`test_lib_pdf_fonts.py`、`test_audit_content_report.py` 覆盖读取、降级与渲染。
5. 文档：folder.md 的模块地图、testplan/requirements 的 FR-26 同步。
