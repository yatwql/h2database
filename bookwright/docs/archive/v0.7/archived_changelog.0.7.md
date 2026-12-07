> 涵盖版本：0.7
> 归档时间：2026-12-07
## [0.7] — 2026-12-07

### 新增
- 门禁按职责分类（`toolchain` / `content` / `artifact` / `deliver` / `build`），工具链 CI 不再按书的内容判定发布。
- 书的专名与源码树事实迁入 `book.toml`（`[sources]`、`[toolchain] book_vocabulary`），脚手架生成的新书出生即如此。
- 图的判据集中到 `lib/figurequality.py`，`diagram_assets.py --gate` 一次跑完（印刷可读性、两形态可切换、清单一致）。
- `make.py snapshot` 一条命令冻结手稿与产物，两者以 `batch` 块互证出自同一次构建。
- `make.py compare --between` 出批次读数（HTML 字节、两版页数、EPUB 字节）。

### 变更
- `render/pdf_font_merge.py` 997 → 650，另出 `pdf_font_plan.py`、`pdf_font_program.py`；焊接结论进产物块并报缺字形码位。
- 两份超 900 行的测试模块按主题拆分；`report` 类阈值改从配置读（`thin_section_chars`、超长行/长句）。
- 发布脚本固化命名约定：`dev` 必须 `X.Y-dev`、`master` 不得带后缀。

### 修复
- 图注与图源的配对、图源距离、EPUB 图片计数、悬空引用、图号顺序与引用重编号。
- 引子重复（同句两次“如图…所示”）与图注行尾正文。
- 半个产物可被读到的形状仍在台账（`rf-224`）。

---

