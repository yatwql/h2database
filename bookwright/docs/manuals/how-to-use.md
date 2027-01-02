# 日常使用流程

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 维度：**任务流水线**——从动笔到交付，每一步做什么、做完怎么确认。

本文只回答"我现在要完成某件事，按什么顺序做"。命令的完整参数见
[CLI 使用](how-to-use-cli.md)，入口清单见[脚本与命令参考](scripts-and-reference.md)。

## 一次全量构建看到什么

按 `4`（一次出全部）之后，界面先给出产物顺序 `Markdown → HTML → EPUB → 标准版 PDF → 印刷版 PDF`，随后逐步打印
「产物 + 阶段」：`Markdown：完成（1.2s）`、`标准版 PDF · 目录链接：完成（3.4s）`、`印刷版 PDF · 校验：完成（18.0s）`。
子进程静默超过 10 秒会补一行 `… 已用 2 分 10 秒，仍在执行`，所以长时间渲染不会看起来像卡死。
两个 PDF 共用同一套渲染管线，但阶段名按产物归属，能把它们区分开。

在「源码 → 手稿」屏按 `1`/`2` 执行分析前，界面会先说被分析树相对上次分析的变化：
`源码清单：已变化（新增包 x 等 4 个，包 +3 / 文件 +12 / 行 +1,204，上次分析 2026-11-24）`。
没变化时显示「与上次一致」，这时重跑分析不会改动任何事实块。

## 1. 三种日常任务

| 我要做的事 | 走哪几节 | 典型耗时 |
| --- | --- | --- |
| 改一段正文、修一处图注 | §2 | 一分钟内 |
| 新增一章或一节 | §3 | 视篇幅 |
| 出一版可交付的 PDF / EPUB | §4 | 数分钟 |

## 2. 改正文

> 让工具重写正文（而不是自己改）时，旧正文先落到 `books/<书标识>/tmp/generated-backup/`：那是**可以清的临时目录**，
> 不是版本库的替代。三个入口是同一个动作——命令行 `analyze --force`、TUI 的「整篇重写」确认、Web 的同名按钮，
> 差别只在交互，不在能力。

1. 只改 `bookwright/books/<书标识>/manuscript/` 下的手稿。这是唯一的内容源，产物全部由它派生。
2. 跑一次按改动范围选的门禁：

   ```bash
   bookwright/scripts/check.sh manuscript   # 只动了手稿
   bookwright/scripts/check.sh docs         # 只动了文档
   ```

3. 看结论：出现文件与行号就按提示改；`✅ pass` 表示这一类问题已经没有了。
   **`0 step(s)` 不算通过**——它说的是「按这次改动的范围，这一档里没有步骤要跑」，
   手稿改动落到文档档上就会是这个结果。改动混了几类时直接用按改动自动选档的那条：
   `bookwright/scripts/check.sh quick`。
4. 想立刻看到效果，重新构建一次：

   ```bash
   python bookwright/src/python/make.py build
   ```

   打开 `books/<书标识>/dist/<book>.html` 即可查看（`<book>` 是 `book.toml [book].merged_name`，默认 `book`，声明 edition 时追加 `-<edition>`；不是书名）。

**做对的判据**：同一条门禁从失败变成通过，且没有引入新的失败项。

## 3. 新增一章或一节

1. 写手稿文件，放进 `bookwright/books/<书标识>/manuscript/`。
2. 在 `bookwright/books/<书标识>/meta/book.toml` 的 `[chapters] files` 里登记顺序；章节清单决定了合并顺序。
3. 章末必备段落按 `[sections] per_chapter` 声明补齐：要哪几段看该声明，每段叫什么由语言包的 `sections` 表给（语言包在哪见 `how-to-write.md` §7），先后与每章题数下限由 `audit/exercises.py` 判；写法同在 §7。
4. 如果这一章负责新的源码包，在 `[chapters.packages]` 里登记归属，避免与别的章重复描述。
5. 跑一遍：

   ```bash
   bookwright/scripts/check.sh docs
   python bookwright/src/python/make.py build
   ```

**做对的判据**：章节结构门禁通过；封面统计里的章数、图数、行数随之更新；合并稿末尾能看到新增内容。

## 3.1 无人值守章节批次

需要让模型按事实上下文重写一章、自动过门禁并由盲评循环修订时，用专用批次脚本而不是在对话里逐轮手工改稿：

```bash
bookwright/scripts/run-chapter-loop.sh \
  --book books/<书标识> --chapter <章文件> --out data/tmp/<批次>
```

默认不设迭代、费用或调用上限，但连续 `--stall-patience`（默认 5，0=关闭）轮没有新的最佳盲评分时自动停为 `stalled-score`，并写 `--out/defect_digest.json` 与 `defect_digest.md`（最佳样稿、最新读数、按管线/LLM 分流的缺陷与恢复命令）；agent 按摘要修代码/提示后再执行同一命令从最佳样稿续跑。只有显式传入 `--max-iterations` / `--max-cost` / `--max-calls` 才启用对应上限。

- 脚本在 `--out/work/books/` 的隔离副本里写作与验证，不改 `books/` 正式手稿；每轮产物落 `--out/iter-NN/`（结构化草稿、候选章、门禁日志、评审包、两名独立评审与分数）。
- 进度看 `--out/status.json`（阶段、迭代序号、累计费用），通过时生成 `--out/PASSED` 并把最终章与评分复制到 `--out/final/`；未过则把评审/门禁缺陷写回反馈后重试。
- 长跑用 `nohup`/tmux 或交给后台，不要占着当前终端；重复执行同一条命令会续跑现有批次。通过后仍需按正常流程把候选章合入手稿并跑 `check.sh` / `make.py check`，批次脚本不代替交付验收。
- 需要 agent 在停滞时自动介入修复并重启时，可用 `bookwright/scripts/run-chapter-supervisor.sh --book ... --chapter <章文件> --out data/tmp/<批次> --max-cycles 5`：循环退出 `stalled-score` 后读取 `defect_digest` 调用 `pi -p` 调查改代码/提示，成功后再启动下一轮。

## 4. 交付一版

1. 先确认手稿是完整的：

   ```bash
   python bookwright/src/python/make.py check
   ```

2. 生成并自动校验三种格式：

   ```bash
   python bookwright/src/python/make.py deliver
   ```

   这一步跑交付组：成员见 `make.py` 的 `GROUPS`、次序见 `STEPS`，它每跑完一步就打印一行 `ok 名称（耗时s）`。中间任一步失败会立刻停下。

3. 到 `books/<书标识>/dist/` 取件：`<book>.pdf`、`<book>.epub`，以及可用于二次排版的 `<book>.md` 与 `<book>.html`。

**做对的判据**：`deliver` 以 `OK` 结束；PDF 页数与体积在预算内；目录可点击且跳转落在正确章节；
`verify_pdf` 的 `FONTS`（没有退化成 Type3 描边）与 `DENSITY`（折行正文行距÷字号）为 ok；
`verify_epub` 的 `CHAPTERS` 为 ok（每个正文文件恰好一个一级标题）。

**页面松紧不对时**，不要改代码，改配置后重新标定：

```bash
# 先量当前版式，与参照 PDF 或数字目标比
python bookwright/src/python/render/pdf_metrics.py --compare 参照.pdf dist/书.pdf
python bookwright/src/python/render/pdf_metrics.py --target pages=<目标页数>,chars_per_page=<目标字符数> dist/书.pdf

# 标定结果写回 base.json 的 [toolchain]（只替换那一个数）
python bookwright/src/python/render/pdf_metrics.py --write-back layout_spacing_scale=0.7
```

## 4.0 内容批次之后：构建一次并重记产物棘轮

图、表、正文成批改动之后，产物侧的读数会跟着动（`CJK_SPACING`、`stability` 的页数/字节/字符、分片缩放）。
这些读数只有**构建之后**才更新，`check` 判的是上一次构建的产物——所以交付前先 `bookctl build`（或 `make.py deliver`）一次，
再按失败行给出的命令重记：`verify_pdf --record-cjk`、`stability --update-baseline --reason "<这次形变来自哪次内容决定>"`。重记是一次评审动作，理由写进基线的 `reviewed` 块（也写进 changelog）。

## 4.1 保留并对比一份历史稿

旧稿不要塞回 `books/<书标识>/manuscript/`，用快照：

```bash
# 冻结：来自压缩包或某天的归档目录（目录无需再打包）
python bookwright/src/python/manuscript/snapshot.py import ../docs-stm.zip june --date 2026-06-11

# 看清单：名称 / 书 / 源版本 / 工具 / 配置指纹 / 文件数 / 字节
python bookwright/src/python/manuscript/snapshot.py list

# 与当前产物比对：跨书或跨源默认拒绝，确认要看才加 --cross
python bookwright/src/python/manuscript/snapshot.py diff 2026-06-11 <新的快照标签>
# 同一次定稿若既有手稿快照又有产物快照，把两边的关联写上（verify 会核对双向）
python bookwright/src/python/manuscript/snapshot.py link accepted manuscript
```

快照落在 `data/snapshots/<书 slug>/<日期>-<标签>/`，`manifest.json` 自带身份（书、源树版本、工具版本、
配置指纹、语种），所以同一天两本书不会混。旧布局（平铺）快照用 `snapshot.py adopt <标签>` 补身份并归位。
把某份历史稿提为体量下限：`content_volume.py --update-baseline --from-snapshot <标签>`。

日常不用记这些子命令：三个入口都能列、建、删快照并把它与当前稿比对——`bookctl snapshot-list`（以及
`snapshot-manuscript`／`snapshot-artifacts`／`snapshot-pair`／`snapshot-delete`／`compare-snapshot`，
标签用 `--snapshot-label`）、TUI 的「书籍管理 › 快照」屏、Web 页面的「快照」区。TUI 那一屏里，三种建法除 1/2/3
也吃 `M`（只冻结手稿）／`D`（只冻结产物）／`B`（成对）：快照列表会随建随删重新编号，字母不会；
`x` 把光标那一行移进回收站。删除只把目录移进快照根下的回收站（删除时才建），
可恢复或彻底清空；构建留下的**归档副本**（`data/archive/<书>/<日期>/`，每天一份）同样三处入口都能列与删：
`bookctl archive-list` / `archive-delete --archive-date` / `archive-trash-list` / `archive-restore` / `archive-empty-trash`，
TUI 在「书籍管理 › 书籍归档文件管理」，Web 页有同名的两张表；比对会按快照自己承载的那一侧量（手稿快照只比手稿、产物快照
只比产物、成对的两侧都比），报告写进 `[reports].dir` 的 `compare-<标签>.md`，重跑覆盖同一份。

## 5. 提交之前

```bash
bookwright/scripts/check.sh p0         # 格式、结构门禁、全量单元套件；耗时看 --estimate
```

这一步与提交钩子跑的是同一套内容；通过再提交，可以避免"提交被钩子打回"的往返。

## 6. 出问题时的顺序

1. 先看是**哪一步**失败：构建、检查、还是交付。
2. 失败输出通常已经给出文件与行号；照它改比读日志更快。
3. 需要完整输出时看 `bookwright/logs/` 下的报告文件（含每步退出码与耗时）。
4. 仍然不明就里，查[常见问题](faq.md)。

## 6.1 门禁说“新问题”时，基线是干什么的

门禁里有一部分判据带**已评审存量**：`books/<书标识>/baselines/` 下的文件记着「目前已知且已接受的问题」。
它不是配置，也不是阈值——是账本：条目只许减少，不许变多；多出来的一条就是这次要处理的新问题。

遇到「新增 N 条 / NEW 漂移 / 无门禁认领」时的顺序：

1. **先当成真问题**：按输出里的文件与行号改文本。绝大多数情况到这一步就结束了。
2. **确认是可接受的现状**（上游改名、历史稿无法回改、判定口径本就如此）：用**那道门禁自己的**
   `--update-baseline` 记账，并在提交信息里写清为什么。不要手改 JSON，也不要用另一道门禁的命令。
3. **查账**：`python bookwright/src/python/manuscript/baselines.py` 列出每个文件的形态、条数与归属门禁；
   加 `--check` 会报空账本、读不出的文件、没有门禁认领的文件与旧文件名。

体量下限另有纪律：先提交手稿、要有人具名（`--reviewed-by`）、只能抬高；确需收缩要写理由
（`--accept-shrink --reason`）。这些安排为什么这样定，属于内容质量方针的范围（管理文档），本手册只讲怎么做。

## 7. 不要做的事

- 不要直接编辑 `books/<书标识>/dist/` 里的任何文件：那是产物，下次构建会被覆盖。
- 不要手工按顺序调用多个审计脚本：入口已经把顺序与依赖固定下来了。
- 不要把历史版本的稿子放回 `bookwright/books/<书标识>/manuscript/`：用快照方式保留（见[配置指南](how-to-config.md)）。
- 不要为了通过门禁而放宽阈值：先确认是文档该改，还是策略确实需要调整。
- 不要随手重记体量基线：要先提交手稿、要有人具名（`--reviewed-by`）、只能抬高；
  确实要收缩再写明理由（`--accept-shrink --reason`），这些都记在基线文件里，事后能查。

## 提交按域拆开

一次提交只改一个域：工具链代码、工具链测试、工具链配置、工具链文档、书籍（`books/<书标识>/`）、基础设施。
`pre-commit` 会按暂存路径检查，跨域直接拒绝——想看每个域该跑哪一档，见 `scripts/check.sh` 的档位说明；
书籍内容怎么改、先跑哪几步，写在 `books/<书标识>/meta/content-process.md`。

修复门禁或提交流程本身被慢门禁卡住时，可用受控的一次性快提：
`BOOK_FAST_COMMIT=1 git commit -m "…"` 先跑 `quick --staged --skip tests-changed`（提交域检查仍执行），
并把待补验记录写到 `bookwright/logs/verify-pending.json`；随后必须用 `scripts/check.sh p1` 补完整验证。
这是过程修复的例外通道，日常提交仍走 `pre-commit` 自动档位。

## 按域分批推送

`pre-push` 看的是**整段推送范围**（`@{u}...HEAD`）：一次 `git push` 带上多个域的提交时，
`--mode auto` 只能为整段选最宽的一档（混域或基础设施退回 `p1`），各域提交前已经跑过的窄档分摊不了。
同一分支把提交按域排好后，可以按域分批推，让每次推送的范围只落在一个域里：

- **按提交顺序逐段推**：先用 `git push <remote> <该段末提交的 sha>:<远端分支>` 推第一段，再推下一段，最后推完剩余提交；每段的 `@{u}...HEAD` 只含该段提交。
- **先推窄域提交再推代码提交**：把文档、测试、配置、书籍域的提交排在代码提交之前，窄域段先推，工具链代码提交最后推。

混合推送时 `pre-push` 会打印可拆分的域与各自对应的 `--mode`，照它拆即可；单域推送或只有基础设施域时不会提示。
每档要跑多少秒用 `python bookwright/src/python/check_runner.py --estimate` 查（读的是各档最近一次从头跑到尾的实测秒数）；
哪个域走哪一档、该域提交前必跑哪些步骤，见 `testplan.md` §1.2–§1.3，这里不复述步骤表。
