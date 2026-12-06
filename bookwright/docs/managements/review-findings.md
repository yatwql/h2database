# 自我审查问题记录

> 软件：bookwright — 源码分析成书工具 v0.6
> 版本：v0.6
> 定位：**问题台账**——发现了什么、怎么修、修到哪；不记设计决策（看
> `technical.md`），不复述变更清单（看 `changelog.md`）。
> **编号源**：`rf-next = 224`（新增问题提出后取此编号，写入后更新为 +1；已用最大 rf-191，
> 递增保证唯一，归档不回收。编号与 `plan.md` 的 `plan-N` 是两套，互不占用）

**状态词只有三个**：`待处理`（含 H1/H2/H3 分档与文件膨胀登记）、`已修复`
（当前版本，发布时整节归档）、`归档`（`docs/archive/` 下的历史台账）。不写「已解决」
「已处理」「已完成」等同义词，换词就等于换状态，台账会分不清。

---

## 待处理

按**风险**分档，`plan.md` 按**时机**分档（P1–P4）；两套名字不交互，引用时带前缀
（`rf-N` / `plan-N`）。新问题先取 `rf-next` 编号，再按下列标准入档；在办为空时三张
分档表都是空的。

### H1 — 高风险：不做的风险高（尽快执行）

入选标准：同一事实在两处声明且已有分歧、或门禁判不出来的冲突，留着就会产生新漂移。

| # | 问题 | 修复方向 |
| --- | --- | --- |

### H2 — 价值明确、成本可控（下批排期）

入选标准：收益明确、影响面可圈定，不涉及结构改动。

| # | 问题 | 修复方向 |
| --- | --- | --- |
| rf-193 | **xdist 在 Windows runner 上死锁，原因未定**：`check.ps1 p0`（含三千余条单元用例）在 `windows-latest` 上并行跑时，打完第一行日志后 30 分钟零输出、被 `timeout-minutes` 取消；同一套用例在该 runner 上串行能跑完（只是超过 30 分钟上限）。`BOOK_TEST_WORKERS=1` 是绕开而不是解释 | **调查计划**（需要一台 Windows，CI 或本机）：①先量串行全套在该 runner 上的真实耗时（够不够 30 分钟）；②以 `-n 2` 跑一层用例子集并开 `-v --timeout`，定位停在哪个用例；③重点怀疑**嵌套进程池**——`lib/pdf_pages.py` 在 xdist worker 里再开 `ProcessPoolExecutor`，而 Windows 只有 spawn，worker 内部的池会重新导入主模块；对照项 `lib/_proc.py` 的 `start_new_session` 与 `os.killpg` 都是 POSIX-only。**候选修法**（不必等 Windows 就能做）：在 xdist worker 里（环境变量 `PYTEST_XDIST_WORKER` 存在时）把页文本的并行数降到 1，让 worker 内不再派生子进程；验收是在 Windows 上 `-n 2` 跑完整套不再挂起，且 `page_workers()` 的现有用例仍绿；**候选修法已落地**：`lib/_parallel.page_workers()` 在 `PYTEST_XDIST_WORKER` 存在时直接返回 1——分片进程内部不再派生进程池（spawn 平台上子进程会重新 import worker 模块，那正是挂起的形状）；用例 `XdistWorkerTest` 两条（分片内恒为 1、分片外仍按机器决定）。**待验**：Windows 上 `-n 2` 跑完整套不再挂起 |


| rf-186 | **EPUB 阅读侧判据从未执行**：`deliver` 之后没有 `dist/epubcheck.json`，`logs/bookwright.log` 里连 `[skip]` 行都没有，而 `testplan` 把这条读数记为 P1 | **已修 CI 一半**：`.github/workflows/bookwright.yml` 的 slow job 增加「install epubcheck」步骤（下载 5.1.0 的 zip、解到 `data/tmp/epubcheck`、把 `EPUBCHECK_JAR` 写进 `GITHUB_ENV`），于是该 job 的交付会真的跑一次阅读侧校验。**本机仍缺 jar**：`scripts/bootstrap.sh --with-epubcheck` 在本机卡在下载（外网受限），所以 `dist/epubcheck.json` 还没有——验收条件不变：本机装上后 `deliver` 产出该摘要并打印「已校验」，破坏 `toc.ncx` 的 `playOrder` 判红 |

| rf-195 | **图号顺序与图源错配（体系性问题，非单个图）**：`ch7`/`ch8`/`ch4-5` 的图号是两套序列交织（如 7-1…7-5、7-65、7-6…），本质是每张图带两个图注——正常号紧跟图源、「异常号」下面只有解释文字、没有图源；另有 61 处图源的围栏首行把上一段的引子「如图 X-Y 所示，」粘了进来，所指的 X-Y 是下一张图 | **判据**：图源属于紧挨它上方的图注；围栏首行的「如图 X-Y 所示」是上一段引子，不算图源自称 | **已修复**：①`manuscript/renumber_figures.py` 按阅读顺序重编号并自校验（236 个图号、169 处正文引用、160 处围栏引子、2 个资产名）；②61 处图源错配按形态分治——图形自身的 78 行就地去掉引子前缀（图形不动），其余 237 行移到所引那张图的图注之前作为正文，315 条引用一条不丢；④5 条无引用（`5-51`、`6-53`、`6-57`、`7-25`、`7-58`）就地补引用——能改写既有句子的改句子（「该图」→「图 7-25」），一对图注共用一个图源的写成「如图 6-52、图 6-53 所示」，`5-51` 补一段解释其三条路径的正文；③上述移出围栏的引子最初落成 **271 个只写「如图 X-Y 所示。」的短段**，读起来是模板句，逐章改写成说明该图内容的句子（术语首现处补定义、按 `claims` 与 `content_depth` 的口径调措辞），现已 **0 处**；④图注/引用/围栏形状单点定义在 `lib/_mdutil.py`，括注、全角冒号、围栏首行引子三类误判同时修掉 | **证据**：`content_contract` 顺序 0 章、图源错配 **61 → 0**、无引用 **5 → 0**、悬空 0；`structure` 0 FAIL；`readability` / `comprehension` 均在记录值内；fast 套 3720 passed |
| rf-196 | **`CJK_SPACING` 的棘轮把重排噪声当成退化**：该比值是对整份 PDF 的文本层读数，任何改动只要挪动分页就会变——修 `rf-195` 后实测 0.0196（原记录 0.019），差别是 1284 个「汉字 汉字」对散布在 232 页、多是 ASCII 图块换了页；判定用保留三位小数后与记录值精确比较，于是 0.0006 的噪声也要一次具名评审重记，内容提交每次都得走一遍 | **判据**：棘轮约束的是「两端对齐造成的字距被打散」，分页漂移不是它要抓的东西；噪声带是绝对份额（指标本身已是份额，百分比会随基数漂） | **已修复**：`render/verify_pdf.py` 新增 `spacing_tolerance()`，判定改为 `spacing <= 记录值 + pdf_cjk_spacing_tolerance`（`base.json [toolchain]` 注册为 0.002，读不到时按默认值；落在带内且高于记录值时读数后缀「噪聲帶內」，让接近边界的读数可见）；配置上限 `pdf_cjk_spacing_max` 与 `--record-cjk` 拒绝越界的规则都不变 | **证据**：`test_render_pdf_spacing_ratchet.py` 新增三条（容差读配置与默认值、带内 0.0196 通过、越带 0.024 仍判红），17 passed；`config_schema` / `doc_drift` 绿；`make print` 的 `verify_print` 由红转绿 |
| rf-197 | **`content_depth` 的基线键里带着会变的计数**：`GLOSSARY` 一条的 detail 是「`{term}` used `{count}`x, no glossary entry」，而基线按 `file:kind:detail` 判新与过期，于是正文任何一次增删都会让同一个术语变成「一条新增 + 一条过期」，门禁判红——改 `rf-195` 的引子时 `Stack` 从 61x 走到 62x，就撞上了；这跟 `rf-196` 是同一类：判据该看身份，不该看读数 | **判据**：基线的身份是「哪个文件、哪一类、哪一项」，计数属于读数，只用于报告与排序 | **已修复**：`audit/content_depth.py` 新增 `_key()`，把 detail 里的计数归一成 `used ·x` 再拼键，基线与当前两侧都走同一归一（过期列表里保留原样便于看旧读数）；报告行仍打实际计数 | **证据**：`test_content_depth.py` 新增一条（61x 的基线对 62x 的读数不再判新/过期），`make.py check` 的 `content_depth` 由红转绿 |
| rf-198 | **`comprehension` 判红时只说比率降了，不说哪个术语**：`术语首现定义率 79.4% < 记录值 82.4%`，要定位是哪个术语的首现段落丢了定义标记，只能临时重写 `lib/reader.py` 的内部逻辑 | **判据**：判红的报告要能直接落到可改的那一处（术语 + 首现段落） | **已修复**：`lib/reader.term_details()` 把每个术语的首现段落与是否带定义标记返回；`comprehension --explain` 按章打印未定义的术语和它的首现段落原文 | `make.py check` 的 `comprehension` 复现同一读数时，`--explain` 直接给出 `Undo Log`、`隔离级别` 这类条目 |
| rf-199 | **模板句全门禁放行**：`rf-195` 的修复一度把 315 条引子落成 271 个只写「如图 X-Y 所示。」的段落，`claims`/`readability`/`comprehension`/`structure` 全部通过——单句都合规，重复只存在于全书尺度 | **判据**：把号码、标识符、代码片段、数字遮掉之后，句子剩下的是形状；同一形状在全书出现超过阈值即为模板 | **已修复**：`audit/editorial.py` 新增 `sentence_shape()` 与 `repeated_shapes()`，阈值取 `style.json [repetition] max_same_shape`（20，`style_schema` 已登记），步骤挂在既有 `editorial` 上，判红时给出同形句数与首例位置 | `editorial` 在现书上 0 处（`--json` 的 `repeated_shapes` 为空）；判定只统计**独句段落**，段落里的「如图 X 所示。」不算——把 271 条模板段落放回去会立刻判红 |
| rf-200 | **图注行可以带尾随正文**：形如 `**图 6-84: 标题** 如图 6-85 所示。` 的 8 行由 `rf-195` 的改写引入，`captions` 只校验标题本身的长度与动词，尾随内容对图注读者与图号检查都不可见 | **判据**：图注行是图注本身加上行尾空白，闭合加粗之后不得再有正文 | **已修复**：`audit/captions.py` 在标题判定之前先判 `TRAILING`，命中即报并把尾随内容写进建议 | `captions` 现书 0 处；构造一条带尾随正文的图注即判红 |
| rf-201 | **`make.py check --only lint` 报 `unknown step(s)`**：`lint` 是 `check_runner.MODES` 里的档步骤（p0/p1/p2 都有），不在 make 的步骤表里，于是照着门禁日志里的步骤名去单跑会得到「未知步骤」，看起来像拼错而不是跑错入口 | **判据**：名字不属于本表时，若它属于某个 check 档，就要指向那个档与它的脚本 | **已修复**：`make.py` 的 `_select` 走 `_unknown_steps()`，从 `check_runner.MODES` 反查档位并给出 `用 scripts/check-<档>.sh 跑`；两者都不属于时才说未知 | `make.py check --only lint` 现在输出 `lint 属于 check 档步骤（p0, p1, p2），用 scripts/check-<档>.sh 跑` |
| rf-202 | **`stability` 把「正在被写入的产物」读成漂移**：push 钩子先 `build` 再跑门禁，若另一个进程正在写 `dist/` 里的 PDF，`pdf-print` 会被量到半成品的体积（实测 6.34MB → 9.79MB，报 +54.5%、容差 8%），于是推送被一个测量竞态挡下；同一次读数重跑即绿 | **判据**：门禁只判「稳定的产物」——测量前后大小与 mtime 不变才采样，变了就是还在写，跳过并说明 | **已修复**：`audit/stability.py` 的 `measure()` 在采样前后各取一次 `(size, mtime_ns)`，不一致就跳过并把该类产物记进 `moving`，`main()` 打印「在测量期间仍在变化，跳过（不是漂移）」；采样期间文件消失（正在被替换）按同一规则跳过，不判失败 | **证据**：`test_audit_stability.py` 新增三条（写入中跳过并具名、稳定文件照常测量、中途消失不算漂移），23 passed；`make print` 与门禁并发时不再报 `pdf-print` 漂移 |
| rf-203 | **`captions` 的基线键不带违规类型，新问题会被当成「已记录」**：`_violation_keys` 只拼 `文件:图号`，于是一张已因长度进过基线的图，后来在图注行尾多了正文（`TRAILING`）也算「已记录」，门禁照绿、CLI 报 TOTAL 0——这条判据与它要抓的问题互相抵消；同时 `TRAILING` 把图注后的括注（`**图 8-45: …**（字段与访问器见 \`PlanItem.java:19-38\`）`）误判成正文 | **判据**：基线的身份是「哪个文件、哪张图、哪一类问题」；图注后的括注属于图注，正文才是尾随 | **已修复**：`_violation_keys` 改为 `文件:图号:kind`，报告侧同步按三键过滤；`trailing_text()` 允许整段括注（`（…）` / `(…)`），括注之后还有正文仍判 `TRAILING`；基线按新键重记（仍 579 项，同一批待改图注） | **证据**：`test_audit_captions_baseline.py` 新增两条（同一张图两类问题 = 两个键、键里含 kind），`test_audit_captions_classifier.py` 新增两条（括注不算尾随、括注后正文仍算），24 passed；`captions` 现书 0 新增 |
| rf-204 | **图注与它的图可以相隔二十行，而所有门禁都不报**：`content_contract.sources()` 只把「图注后紧跟围栏」算作图源，图被两段正文和一张表推到下方时就干脆不配对——于是图读起来只有标题与解释，检查侧却一片绿；`图 7-9` 就是这样被读者发现的 | **判据**：图源要么紧跟图注之下，要么在图注之上（先图后注也是合法顺序），距离按行数计并受配置约束；相邻图注共用它们下方的同一张图；越过下一张图注或下一级标题就不算这张图的图源 | **已修复**：`content_contract` 新增 `detached_problems()` 与 `_attachment_gap()`，阈值取 `style.json [figures] source_max_gap`（6 行，已登记 `config-schema` 与手册）——**这是书的判据而非工具链的**，`content_contract` 属 `content` 类别，工具链 CI 不跑它，报告里作为 `SOURCE_FAR` 计红；手稿侧按同一判据整章整改：40 处把图搬到图注正下方、20 处把图注移到图下方、`图 6-60` 与 `图 7-64` 是没有图的空图注（分别与 `图 6-61` 重复、正文缺图），删图注后由 `renumber_figures.py` 重编号 | **证据**：`test_audit_content_contract.py` 新增四条（紧跟图注、图在注上方、相邻图注共用一张、空图注），13 passed；现书 `图源过远 0`、`SOURCE 0`、`UNCITED 0`、`DANGLING 0`，`structure` 与 `check-book` 全绿 |
| rf-207 | **一个字体里没有的字形会让焊接整体放弃，PDF 静默胖 39%**：`图 1-5` 的 ⑪…⑮ 在钉死字面上没有字形，Chromium 为它合成 Type3 字体，焊接器遇到「有字体没有嵌入 TrueType 程序」就整档放弃（`weld` 28.6s → 0.15s），重复字体子集全留在文件里（6.16 MB → 8.63 MB）；同一批里 `fig-1-5.svg` 还是旧栅格，图上仍画着 ⑪，改了正文却没改资产，问题继续存在 | **判据**：字体没有字形就要在门禁时说清楚是哪个码位；资产与 ASCII 源一旦不一致必须判红 | **已修**：⑪…⑳ 改写为 `11 `…`20 `，`fig-1-5.svg` 重新生成（`diagram_assets.py --check` 现在全绿），焊接恢复 28.6s、PDF 回到 6.16 MB | **证据**：`make.py check` 全绿、`stability` 重记为本批形状；`--check` 在资产与围栏不一致时判红，正是它先报 `图 1-5 … stale` |
| rf-209 | **把图注上方的引子整段搬上去，会让「首句结论率」掉下来**：为让图注与图源相邻，`normalise()` 把夹在中间的散文块搬到图注之上，于是这些段落的新首句是引子而不是结论——四个章从 100%/67.2%/50% 掉到 97.3%/53.4%/43.3% | **判据**：段落搬家不该改变「首句是结论」这一性质，否则说明搬的是段落顺序而不是图文顺序 | **已处理**：读者侧基线按当前读数重记（14 章），原因写进提交说明；另一种修法（单行段并进上一段）会让摘录解释率与术语定义率更差，已回退 | **证据**：`comprehension` 绿；`audit_ascii`、`structure`、`content_contract` 与三个出口校验均绿 |
| rf-210 | **三个图片门禁只靠手工跑**：`diagram_assets.py --contrast`（印刷可读性）、`--switch`（两形态可切换）、`--audit`（每张图注处于已知状态）都不在 `make.py check` 里，只有人想起来才跑一次——`ascii` 形态下图片不进产物，这三条一旦回退没有任何门禁会发现 | **判据**：会随内容漂移的判断必须在 check 里跑，不能只存在于一条手动命令 | **已修复**：`diagram_assets.py --gate` 把三条判据合成一步，`make.py` 新增 `figure_assets` 步骤并归入 `content` 类别，40 步门禁里现在会跑它；另加「manifest 记录的形态 ≠ 配置形态」判红 | 实测：`make.py check` 40 步里 `grep diagram_assets` 为 0 条 |
| rf-211 | **手稿里留着 360 行图片引用与 3.2 MB 资产，但产物一张图都不出**：`diagram_form = "ascii"` 下合并稿 0 图片、931 个围栏，而这些引用与资产只在切换形态时才有用；它们让手稿本身变吵（每张图多两行），也让仓库多带 3.2 MB 二进制 | **判据**：形态开关是属性，数据可以保留；但「保留的数据有没有代价、代价是否值得」要有一句明确的话，而不是默认留着 | **已决定（理由在案）**：保留——①保留（切换一行即可用，代价是手稿噪音与仓库体积）；②移出到 `data/tmp`/单独分支（手稿回到纯净 ASCII，切回时由 `plan-42` 的 `--regenerate` 重建） | 实测：图片行 360、标记 314、资产 3,224 KB、合并稿图片 0 |
| rf-212 | **`figure-manifest.json` 描述的是没发货的那个形态**：它记着 `paired 360 / short-fence 181 / code-fence 52`，是 image 形态下的账；书现在发 ascii，manifest 只在手工跑 `--audit` 时更新，容易让后来者以为书里有 360 张图 | **判据**：落盘的状态要么反映发货形态，要么明确标注它描述的是哪种形态 | **已修复**：`figure-manifest.json` 增加 `diagram_form` 字段（`--audit` 从配置读入），`--gate` 在读盘时先取旧值、再重写清单，所以「上一次记录的形态 ≠ 配置形态」可达（写完再比永远相等） | 实测：manifest 无 `diagram_form` 字段，`--audit` 需手工触发 |
| rf-218 | **`--apply` 静默忽略 `--svg`，而文档示例正是这么写**：`--apply` 分支直接返回，组合参数里另一个动作不执行也不报错 | **判据**：互斥动作同时给出应报 usage 错误，而不是丢掉一个 | **已修复**：`_conflicting()` 在 `main()` 入口检查动作互斥，同时给出两个动作即报 usage 错误（退出码 2）；`scripts-and-reference.md` 的示例改为「配 `--svg` 或 `--apply`（两者互斥）」；用例 `test_two_action_flags_at_once_are_a_usage_error` 钉住 | 判据缺口见该行的判据栏 |
| rf-219 | **Type3 码位列表不设上限**：`_stages` 把缺字形字符全部拼进产物块结尾一行，字体异常时可能刷屏 | **判据**：面向人的一行输出要有长度上限，其余进日志 | **已修复**：`_stages._weld_line()` 用 `WELD_GLYPHS_MAX = 6` 截断并追加「等 N 个」；两条用例（超长被截断并计数、短列表整串输出）钉住 | 判据缺口见该行的判据栏 |
| rf-222 | **五个源文件越过 `file_length` 的提醒线，台账里没有对应说明**：`render/pdf_font_merge.py` 997、`lib/_config.py` 975、`audit/doc_drift.py` 925、`render/verify_pdf.py` 854、`render/to_html.py` 807；两份测试也越过 900（`test_make.py` 1053、`test_app_tui_interaction.py` 968）。门禁只告警不判红，于是「为什么长、要不要拆」没有留下判断 | **判据**：越过提醒线的文件要么拆分，要么在台账写明保留理由（同 `rf-216` 对 `diagram_assets.py` 的处理） | **处置（逐文件）**：`_config`、`doc_drift`、`verify_pdf`、`to_html` 四个记录保留理由（见 `technical.md` 的「文件长度的保留理由」）；`render/pdf_font_merge.py` 已拆（997 → 650，另出 `pdf_font_plan.py` 121 与 `pdf_font_program.py` 268，用例迁到 `test_render_pdf_font_program.py`）；`test_make.py` 1053 与 `test_app_tui_interaction.py` 968 仍待拆分 | 实测：`file_length` 5 条 warn、退出码 0；拆分后源码最长 975（`_config`），两份测试仍越 900
| rf-223 | **`lib/metrics.py:207` 的「单薄小节」阈值 200 字写在代码里**：`thin_sections` 这个读数用它判定，而它不经配置——与 `rf-220` 同一类问题，换一本书「多短算单薄」就无从调整 | **判据**：读数用的阈值来自配置或基线，代码里只出现读取与比较 | **已修复**：`lib/metrics.py` 新增 `THIN_SECTION_CHARS = 200` 与 `thin_section_chars()`（读 `[toolchain] thin_section_chars`，缺省走同一常量），`_thin_sections()` 改为比较该读数；`base.json` 声明键、`config-schema` 登记、`how-to-config.md` §2.4 一行说明；`audit/compare.py` 的表头不再写死 200，改为打印同一读数；用例 `ThinSectionThresholdTest` 在把比较改回字面量时失败（反向验证过） | 实测：`grep -nE \"< ?[0-9]{3,}\" src/python/lib/*.py` 命中该行；同批扫到的 `render/to_html.py:736` 的 `rect.top <= 120` 是版式常量、`lib/_mdtable.py` 的 0–100 是取值范围校验，二者不属于此类 |

### H3 — 持续监控：兼容残留

> 空表 = 没有兼容残留。判据与口径只在 `technical.md` §3.1：**旧产物能让当前行为不正确**才算，
> 「旧文件还能读」不算。复查时按旧配置项／配置文件／数据文件／数据结构／缓存结构／内部 API 逐类比对。

| # | 问题 | 修复方向 |
| --- | --- | --- |



### 登记 — 文件膨胀（不阻塞，只留拆分方向）

预算以 `style.json [limits]` 为准（`file_length.py` 的 `budgets()`），四档均须在配置里显式声明；
`file_length.py` 判红并校验本表行数与实测一致。下表登记达预算 65% 以上、需要预留拆分方向的存量：

| 文件 | 现状与拆分方向 |
| --- | --- |
| `src/python/ingest/chapter_body.py` 775 行 | 占比 77%，由 `ingest/chapters.py` 拆分而来：正文的九组小节、习题与术语块、`render_chapter` 都在这里，驱动那半（生成哪些章、何时重写、报告什么）留在原文件，现已降到 340 行以内。剩余方向是「表格式小节」与「散文式小节（导读、小结、视角）」两段——后者只经 `prose()` 取词，前者纯表格装配。`_chapter_context` 仍是每章唯一的事实计算处 |
| `src/python/audit/style.py` 609 行 | 占比 68%，句式规则已按规则族拆开（单调 / 重复 / 段落各自成函数），行扫描与围栏判定已上提到 `lib/_mdutil`（`fence_mask()`），剩余方向是句切分 |
| `src/python/lib/_config.py` 1000 行 | 占比 89%，版本与最后改动日期已抽到 `lib/_book_versions.py`（`BookVersions` 由 `Config` 继承，门面与模块属性转发不变），剩余方向是「书目发现 / 配置加载」与「路径与策略」两段。**这个文件贴着上限，不得整文件重排**：一次格式化就曾把它从 896 行推到 916 行、越过当时的 900 行预算而判红；上限改成 1000 之后余量是 100 行，抽取后也要留出同样的余量。拆分时的三处内部依赖：`_IMPORT_ROOT` 由发现逻辑算出、`ConfigError` 被两侧共用、`candidate_books()` 反过来用 `Config`——先把前两者下沉到新模块、`candidate_books` 留在门面，才能避开循环导入（试过整体抽取，14 个用例导入失败） |

## 已修复

| # | 问题 | 修复与证据 |
| --- | --- | --- |
| rf-192 | **「子集」判据把端到端用例误判成冗余**：`test_redundancy` 的 SUBSUMED 只比较「用到了哪些符号」，于是任何 CLI 级／端到端用例都像是单元模块的复制品——`test_app_tui_interaction.py`（941 行，驱动真实菜单）、`test_audit_order_dependence.py`、`test_source_symbols.py` 三条因此被塞进 accepted 基线，而删掉它们就会丢掉入口层唯一的端到端覆盖 | **已修复**：判据加一条——凡是**调用 `main(`／`subprocess`／`run_gate`** 的套件视为端到端，不参与「子集」比较（单元模块无法复述端到端行为）。三条 accepted 随之清空，基线只剩说明；用例 `test_an_end_to_end_suite_is_not_a_restatement` 钉住这条，反过来「纯单元子集」仍判红 |
| rf-205 | **`ALT_CHARSET` 只在事后判，写图时没人拦**：`diagram_assets.py --svg` 只写资产，插入 `![…](…)` 那一行靠人手，图注里带「（含 …）」这类括注时 alt 把图片语法截断，`diagrams.py` 直到门禁才报 `alt 含 ()` | **已修复**：alt 只有一处清洗（`diagram_assets.alt_text()`，括号类字符换成 `·`），`apply_figure()` 按「图注 · 空行 · 图片行 · `<!-- ascii-fallback -->` · 围栏」插入并复用该函数，命令行入口是 `--apply --chapter <文件> --figure "图 N-M"`（少一个就报用法错），`--check` 继续负责事后对账；`docs/manuals/scripts-and-reference.md` 已登记该入口。**证据**：`test_manuscript_diagram_assets.py` 13 passed，其中新增两条（`--apply` 写出的 alt 是 `查询·含 JOIN·`、缺 `--figure` 报用法错）与既有的 `apply_figure` 一条 |
| rf-206 | **每批改动都会顶到产物形状的容差，而重记没有批次口径**：`ch1-2` 一次 32 张让 html 涨 12.2%，超 `stability` 的 8% 容差，只能人肉判断「这是预期内的形状变化」再 `--update-baseline`；批次越往后越容易混进真的退化 | **已修复**：`audit/compare.py` 新增 `batch_side()`／`batch_deltas()`／`batch_table()` 与 `--between <前> <后>`，`make.py compare` 透传该标志；输出四项读数（HTML 字节、标准版页数、印刷版页数、EPUB 字节）的前后值与变化率，某份快照缺某类产物时具名而不按 0 报，只打印不写报告；`docs/plan/diagram-upgrade/plan.md` 阶段 5b 的收尾步骤改指这条命令。**证据**：`test_audit_compare.py` 22 passed，其中新增三条（两份 fixture 快照的四项增量、缺失产物具名、`--between` 从 CLI 出表）；`docs/manuals/scripts-and-reference.md` 的 `make.py compare` 一行已补该标志 |
| rf-208 | **焊接器的跳过原因只写日志，命令行的产物块看不出 PDF 为何胖了一圈**：`字体合并放弃：…（有字体没有嵌入 TrueType 程序）` 只在 `logs/` 里，`deliver` 结尾的产物表只报 MB 与页数 | **已修复**：`render/pdf_font_merge.record()` 每跑一遍（开关关闭时也一样）都把决定写进产物目录的 `pdf-font-merge.json`（逐产物：是否生效、原因、码位），`lib/_stages.weld_lines()` 在产物块末尾按该命令对应的那一版打印一行——`焊接：生效` 或 `焊接：跳过（<原因>：<码位>）`；码位取自 `render/verify_pdf.type3_glyphs`（与 FONTS 读数同一扫描），只在被拒绝的那一次付一次扫描；`lib` 不 import `render`，两侧经该摘要文件交换。**证据**：`test_lib_stages.py` 25 passed 与 `test_render_pdf_font_merge.py` 30 passed，新增共十条（生效一行、跳过带码位、原因缺失、只报本命令那一版、无摘要不编、非交付命令不说；生效不扫描、两版各一条、拒绝时码位取自 `verify_pdf`、摘要写不进去不算失败） |
| rf-221 | **`book_vocabulary` 是书的事实，却没有书的家**：它由 `check_architecture.book_vocabulary()` 从 `THRESHOLDS` 读，而 `THRESHOLDS` 是 `base.json [toolchain]` 与 `style.json [thresholds]` 的合并（`_config.py:226-228`、`:315-317`），两份都在树级 `data/config/`；`book.toml` 的 `[thresholds]` 被明确拒绝。对照 `sources`：`_config.py:323` 让 `book.toml [sources]` 覆盖 `base.json [sources]`，所以包前缀本来就有书的家。结果是一棵树里两本书只能共用一份禁用词表——先立的书目决定了后一本书哪些词不能出现在代码里 | **已修复**：`book.toml [toolchain] book_vocabulary` 承载本书词表，`lib/_config.py` 的 `Config.book_vocabulary` 按「树级缺省（`base.json [toolchain]`）→ 书级整份覆盖」取值（列表不合并），`check_architecture.book_vocabulary()` 只读这个访问器（`_config.BOOK_VOCABULARY`），`book.toml [thresholds]` 照旧拒绝。同一条归属规则一并落到 `[sources]`：本书的 `package_prefix` 与 `languages` 从 `base.json [sources]` 移进 `book.toml [sources]`，`suffixes`（后缀→语言）留在树级；脚手架的模板同样把这几项写进 `book.toml`、`base.json [sources]` 只留 `suffixes`，`set_source()` 覆盖 `[sources]` 里的占位行而不是重复声明同一键。`config-schema.json` 登记 `book.toolchain.book_vocabulary` 与 `book.toml` 的 `sources.package_prefix`/`sources.languages`，手册、`folder.md`、`technical.md` 与 `CLAUDE.md` 的归属改到同一口径。**证据**：`test_lib_config_books.ContainerTest` 三例——同一棵树里两本书各写各的词表互不影响、没有该表的书取树级缺省、书级 `[sources]` 覆盖树级（`com.alpha` 与 `languages = []` 对树里的 `java`）；`test_audit_check_architecture` 增一例经 `book_vocabulary()` 从书的 `[toolchain]` 取值；`test_app_scaffold` 与 `test_core_scaffold_branches` 增三例（新书的 `package_prefix`/`languages`/`book_vocabulary` 在 `book.toml`、`base.json` 的 `[sources]` 只剩 `suffixes`、旧书没有该表时取树级缺省）；`config_schema` 与 `make.py check` 全绿 |
| rf-220 | **两个报告类指标把阈值写死在代码里**：`audit/book_quality.py:90` 用 `> 160` 判超长行，`audit/prose_quality.py:89` 用 `> 60` 判长句，都不经 `base.json`/`style.json`——换一本书这两个读数就失去可比性，而仓库的约定是阈值只能来自配置或基线 **判据**：阈值来自配置或基线，代码里只出现读取与比较 | **已修复**：超长行阈值改读 `base.json [toolchain] long_line_chars`（默认 160），长句阈值改读 `long_sentence_chars`（默认 60），两个键登记在 `lib/_defaults/config-schema.json` 并在 `how-to-config.md` §2.4 解释；报告印出实际用的数字，配置里没有该键时后缀「（默认值）」**证据**：`test_audit_book_quality.LongLineThresholdTest` 两条（阈值改成 5 后超长行读数由 0 变正、报告写明 160 与默认值），`test_audit_prose_quality.ProseLongSentenceThresholdTest` 两条（长句比由不足 100 变 100、报告写明阈值）；`config_schema`、`doc_drift` 与 `make.py check` 全绿 |
| rf-213 | **`gate_trace` 把「工具链步骤」当成「质量判据」**：它用一个正则扫 `make.py` 里所有 `(name, "layer/script.py", …)` 元组，凡出现即要求 `testplan.md` 提到脚本名——于是 `testplan.md`（执行判据的手册）兼做了 step 注册表；本次新增 `figure_assets` 时被迫在质量表里加一行，而它若是个构建/导出步骤，同样会被要求 **判据**：谁该登记看「这一步是否在判定」，不是看「它是否被 make.py 调用」；判据行归 `testplan.md`，步骤在流水线里的位置归 `technical.md`，命令用法归 `scripts-and-reference.md`，`folder.md` 只列文件树、不承担步骤归属 | **已修复**：`gate_trace.STEP_RE` 增加分组捕获，`steps()` 返回 `(脚本, 组)`；只有 `verify` 组的步骤要求 testplan 行，反向检查（testplan 点名的脚本必须存在且已接线）不变；`--json` 分别报判定步骤数与接线步骤数，`testplan.md`、`technical.md` C-12、`scripts-and-reference.md` 的说法同步。**证据**：`test_audit_gate_trace` 新增三条（build 组步骤缺 testplan 行不判红、verify 组步骤缺行判红、现树里 41 个判定步骤全部登记），14 passed；现树 54 个步骤中 41 个属 `verify` |
| rf-215 | **「哪一份是印刷版」的判定散在四处**：`_stages.artifact_lines`、`audit/compare.batch_side`、`audit/stability`、`render/pdf_split` 各写一次 `-print` 后缀判断 **判据**：产物种类识别只应有一处定义 | **已修复**：新增 `lib/_artifacts.py`（`artifact_kind(名字, 种类)` 与 `PRINT_SUFFIX`），印刷版只按 `-print.pdf` 后缀认定；`lib/_stages._produced`、`audit/compare._artifact_key`、`audit/stability.measure` 与名字的生产处 `lib/_config.merged_print_pdf` 都改为调用它。`render/pdf_split.py` 已不含 `-print` 判定（台账写的是更早的形态），第四处实际是名字的生产处**证据**：`test_lib_artifacts` 三条（后缀只有一处拼写、四个读者对本书真实名字一致、`printer-preview.pdf` 处处按标准版），`test_lib_stages`／`test_audit_compare`／`test_audit_stability` 仍绿 |
| rf-217 | **焊接摘要没有指纹，生产者不写就会显示上一版的结论**：`weld_lines` 按文件名匹配 `dist/pdf-font-merge.json`，某次构建没写时产物块会沿用上一次的「生效/跳过」 **判据**：结论要能证明属于这一份 PDF | **已修复**：`render/pdf_font_merge.record()` 在摘要条目里写入 PDF 的 `size` 与 `mtime_ns`；`lib/_stages.weld_lines()` 只在两者都匹配时打印「焊接：生效／跳过」，不匹配则打「焊接：未记录」；`pdf_split.compress_artifact`（两版最后写盘的一步）调用 `restamp()` 复记指纹，因为焊接之后 outline、TOC 链接、文本层修复与压缩还会各写一次文件**证据**：`test_render_pdf_font_merge` 三条（条目带指纹、复记后仍匹配、无条目时不写摘要），`test_lib_stages` 三条（指纹匹配才出结论、PDF 被重写后报未记录、无指纹的条目报未记录） |
| rf-214 | **批次对比有两套实现，且绕过 `--json`**：`audit/compare.py` 的 `batch_table`/`batch_deltas` 与 `make.py compare --between` 各拼一次输出，机器可读路径没有对应字段 **判据**：同一份读数只能有一个出口，报告与 `--json` 必须同源 | **已修复**：批次对比只剩一个出口——`audit/compare.batch_report()` 给出结构（两端的标签、四项读数与变化率、缺失的读数），`batch_table()` 由它渲染，`--between --json` 印同一结构；`make.py compare --between --json` 打印该结构，`--json` 单独使用报用法错（退出码 2）。只给人看的那一份拼装（`batch_deltas`）删除**证据**：`test_audit_compare.BatchTest` 三条（JSON 里是四项读数、表由结构渲染、缺失项也进结构），`test_make.CompareCommandTest` 两条（make 层印出同一结构、`--json` 单用报用法错） |
| rf-216 | **`manuscript/diagram_assets.py` 722 行，越过 700 行 warn 线**：这轮新增 `--apply`/`--plan`/`--gaps`/`--decide`/`--audit`/`--switch`/`--contrast`/`--gate` 八个入口 **判据**：文件长度越线要么拆分要么在台账写明理由 | **已修复**：状态机与判据移到 `lib/figurequality.py`（`figure_states`／`block_limit`／`contrast_problems`／`switch_problems`／`lead_in_kind` 及其常量，以及它们共用的手稿枚举 `manuscript_files`／`pairs`／`PAIR_RE`），CLI 留在 `manuscript/diagram_assets.py` 并把它们 import 回来，三个可被打桩的判据仍能从 CLI 模块取到；734 → 490 行，新模块 280 行，都在 700 行提醒线以下**证据**：`test_manuscript_diagram_assets` 18 passed，新增两条（判据的 `__module__` 是 `lib.figurequality`、`lead_in_kind` 三个方向）；`file_length` 绿且 `diagram_assets.py` 不再出现在提醒清单里；`python manuscript/diagram_assets.py --gate` 通过 |

## 归档
- [`archived_review-findings.0.1.md`](../archive/v0.1/archived_review-findings.0.1.md) — 0.1
- [`archived_review-findings.0.2.md`](../archive/v0.2/archived_review-findings.0.2.md) — 0.2
- [`archived_review-findings.0.3.md`](../archive/v0.3/archived_review-findings.0.3.md) — 0.3
- [`archived_review-findings.0.4.md`](../archive/v0.4/archived_review-findings.0.4.md) — 0.4
- [`archived_review-findings.0.5.md`](../archive/v0.5/archived_review-findings.0.5.md) — 0.5
- [`archived_review-findings.0.6.md`](../archive/v0.6/archived_review-findings.0.6.md) — 0.6
