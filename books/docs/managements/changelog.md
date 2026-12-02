# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.5] - 2026-12-02

### 变更

- 版式默认值从代码搬进数据：`lib/_defaults/layout.json` 用命名档位（`reading`／`compact`）给出全部 `layout_*` 键的缺省，书用 `[toolchain] layout_profile` 选档位、再逐键覆盖，未知档位按配置问题报出而不是静默回落；`reading` 与原先的取值逐键相同，本书两份产物一个数都没动。
- 测试档提速：`tests` 步按机器自适应并行（pytest 按文件分派到 `min(CPU−1, 4)` 个进程），没装 `pytest-xdist`、可用 CPU 不足 4 个或 `test_workers` 写 1 时发出的仍是原来那条串行命令；新键 `test_workers`（`0` 自适应）。本书快档实测 103s → 29s（3,337 条用例，四轮全绿）。`order` 两遍保持串行：它量的是同一进程里的顺序依赖。
- 发布链路提速约一半（570s → 276s，`--force` 全量）：`p2` 的独立步骤改为分相位并行（`build` → `{lint, gates}` ∥ `{tests, order}` ∥ `{slow}` → `deliver`）；`order` 复用 `tests` 写下的 junit，只跑逆序一遍；同 HEAD 干净树上通过的 `p1` 可顶替 `p2` 的 `lint`/`gates`/`tests`。
- 复用窗口必须自证：运行记录写明产出了哪些产物，缓存只在文件仍在且不早于那次运行时生效；`write_manifest` 遇到缺产物抛错（退出码 2）而不是静默跳过。
- 门禁档位：`build` 移到 `p1`/`p2` 头部——读 `dist/` 的门禁过去判的是上一次交付，全新克隆直接判红；`fast-gates` 退出这两档（它是 `gates` 的真子集，并由用例钉住该包含关系）。
- 引擎拆分：`check_runner.py` 按「策略 / 执行 / 运行记录」拆成三个模块（新增 `check_record.py`、`check_lanes.py`），入口行为不变。
- 版式：正文字号改为由**版面几何**推导（纸宽 − 2×最小边距 ÷ 每行字数，向下取整），新增可读下限 `layout_body_min_ratio`；同时修掉「推导从未生效」的两处——`body_size_px()` 与 `column()` 互为输入、样式表缺 `body { font-size }` 一行。本书标准版 849 → 826 页。
- 体积：新增 `render/pdf_size.py`，用 pikepdf 只重写文件结构（对象流、xref 流、内容流再压），字体程序原样搬运；本书 `pdf_optimize` 关闭（ghostscript 会重建 CJK 的 `/ToUnicode`），标准版 9.66 → 9.03 MB。
- 字体：`verify_pdf` 增 `FONT_SWAP`——字体集与 `data/baselines/pdf-fonts.json` 不一致时提醒重测 gs 安全性，只提醒不判红；`--record-fonts` 记录当前字体集。
- 基线清点：`manuscript/baselines.py --check` 恢复全绿——体积账本按嵌套的 `manuscript.files` 计数，本就该为空的三个棘轮不再被建议删除，`stability.json` 与 `coverage.json` 补上统一信封。
- 台账纠正：两份 PDF 的对象账按「从 `/Root` 出发的可达性」重测——印刷版 26 个 Form、标准版 7 个 Form **全部可达**，两文件里唯一不可达的只有对象流、xref 流与 info 字典，因此不新增任何清理步骤（`render/pdf_size.shrink` 已收集真正不可达的对象）；原先「19 个不可达装饰」的判据作废，那 19 个是逐章横幅的渐变软掩码，印刷版比标准版多出的 82 KB 是它自己的版面载荷。统一章首横幅另立一单待审批，本版未实现。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — v0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — v0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — v0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — v0.4
