# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.6] - 开发中（未发布）

### 变更

- 已完成的那一半提前归档：`font-subsets`、`layout-base`、`rename-books-dir`、`evidence-density` 四个迭代目录与本段、本版本的已修复台账一起移入 `docs/archive/v0.6/`；0.6 继续开发，后续完成的条目在 0.6 正式发布时再归档进同一个目录（工具按版本追加，不覆盖，重复运行不产生改动）。

## [0.5] - 2026-12-02

### 变更

- 版式默认值从代码搬进数据：`lib/_defaults/layout.json` 用命名档位（`reading`／`compact`）给出全部 `layout_*` 键的缺省，书用 `[toolchain] layout_profile` 选档位、再逐键覆盖，未知档位按配置问题报出而不是静默回落；`reading` 与原先的取值逐键相同，本书两份产物一个数都没动。
- 测试档提速：`tests` 步按机器自适应并行（pytest 按文件分派到 `min(CPU−1, 4)` 个进程），没装 `pytest-xdist`、可用 CPU 不足 4 个或 `test_workers` 写 1 时发出的仍是原来那条串行命令；新键 `test_workers`（`0` 自适应）。本书快档实测 103s → 29s（3,337 条用例，四轮全绿）。`order` 两遍保持串行：它量的是同一进程里的顺序依赖。
- 发布链路提速约一半（570s → 276s，`--force` 全量）：`p2` 的独立步骤改为分相位并行（`build` → `{lint, gates}` ∥ `{tests, order}` ∥ `{slow}` → `deliver`）；`order` 复用 `tests` 写下的 junit，只跑逆序一遍；同 HEAD 干净树上通过的 `p1` 可顶替 `p2` 的 `lint`/`gates`/`tests`。
- 复用窗口必须自证：运行记录写明产出了哪些产物，缓存只在文件仍在且不早于那次运行时生效；`write_manifest` 遇到缺产物抛错（退出码 2）而不是静默跳过。
- 引擎拆分：`check_runner.py` 按「策略 / 执行 / 运行记录」拆成三个模块（新增 `check_record.py`、`check_lanes.py`），入口行为不变。
- 台账纠正：两份 PDF 的对象账按「从 `/Root` 出发的可达性」重测——印刷版 26 个 Form、标准版 7 个 Form **全部可达**，两文件里唯一不可达的只有对象流、xref 流与 info 字典，因此不新增任何清理步骤（`render/pdf_size.shrink` 已收集真正不可达的对象）；原先「19 个不可达装饰」的判据作废，那 19 个是逐章横幅的渐变软掩码，印刷版比标准版多出的 82 KB 是它自己的版面载荷。统一章首横幅另立一单待审批，本版未实现。
- 印刷版的章首横幅改成一份共享对象：新增 `render/pdf_shared_forms.py`，在交付链末端把「画的是同一件事」的 Form XObject 收成一个、各页资源改指向它（比较前按被引用对象的摘要重命名资源名，`/BBox`、`/Matrix` 或资源不同的不并），本次交付 Form 26 → 11、对象 3,970 → 3,940、9,214,640 → 9,208,964 B，829 页与 657 条大纲不变，`verify_pdf --print` 绿、整份文件逐页栅格逐字节相同。
- 字体子集合并可用：`pdf_font_merge` 打开后，合并期把各分卷的字体程序焊成每面一份，双版各量一次：程序 152 → 6，程序存储各减 2.51 MiB，整档 9,038,744 → 6,161,311 B、9,114,572 → 6,244,827 B（各 −2.74 MiB），页数 849 / 831 与 657 条大纲逐条不变，逐页抽取文本 849/849、831/831 逐字符相同。上一轮唯一卡住它的「任」后多一个空格，根因不是 `/W`：改写给「任」分了码位 0x0020，而一个字符集里没有空格的字体面会被阅读器把 0x20 当成空格计宽（pypdf 的 `space_width=200.0` 回落），越过字距阈值就补一个空格；现在 0x20 只给 `/ToUnicode` 是空格的字符，其余字形跳过该码，焊出的程序里留 `.notdef` 占位。开关在本书的 `base.json` 打开，工具链缺省仍为关。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
