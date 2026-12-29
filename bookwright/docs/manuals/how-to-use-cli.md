# CLI 使用

> 维度：**命令行——入口、参数、退出码与组合用法**
> 软件：bookwright — 源码分析成书工具 v0.10-dev

命令行入口是 `bookwright/src/python/app/cli.py`。日常请用薄封装 `bookwright/scripts/bookctl`
（Windows：`bookctl.ps1`），它与 `launch`/`scripts/python` 共用 `scripts/_python.sh`（Windows 为 `_python.ps1`）
解析解释器（规则见《与虚拟环境》），不必输入 python 路径：

```bash
bookwright/scripts/bookctl status              # 书籍 + 配置 + LLM 状态
bookwright/scripts/bookctl analyze             # 源码 → 手稿：缺文件的章写整章骨架，已有文件的标记块就地重算，正文不动
bookwright/scripts/bookctl analyze-llm         # 同上，并给新写/重写的章节用 LLM 起草导读/小结，末尾自动跑有界长文审稿
bookwright/scripts/bookctl longform-review     # 独立长文审稿：当前章节起草/三视角审稿/有界修复，写只读报告
bookwright/scripts/bookctl analyze --refresh-facts   # 只重算标记块：缺文件的章跳过并报告（不写新骨架）
bookwright/scripts/bookctl analyze --force     # 整篇重写（旧正文会先备份，见《怎么用》§2）
bookwright/scripts/bookctl build               # 手稿 → 合并 Markdown + HTML
bookwright/scripts/bookctl archive-list      # 归档副本：日期、含手稿还是产物、文件数、占用、保留天数
bookwright/scripts/bookctl archive-delete --archive-date 2026-12-07   # 移进 <archive>/.trash/（可恢复）
bookwright/scripts/bookctl archive-trash-list # 归档回收站：目录名、原日期、删除时间
bookwright/scripts/bookctl archive-restore --archive-date <目录名>    # 按原日期放回（日期被占用就拒绝）
bookwright/scripts/bookctl archive-empty-trash                        # 彻底删除回收站里的副本
bookwright/scripts/bookctl content-report     # 全维度分析报告：产物字体/版式/文本层/图片/链接/表格 + 手稿句长/图注/坐标/密度
bookwright/scripts/bookctl content-report --json  # 同一份报告的结构化 JSON（Web 与 Agent 读它；读数与快照比对同源）
bookwright/scripts/bookctl make cover --judge-only  # 只判已有 .coverage（配合合并量测）
bookwright/scripts/bookctl check               # 全部质量门禁
bookwright/scripts/bookctl make test --full   # 含 chromium/pandoc 的完整测试（透传 make.py）
bookwright/scripts/bookctl deliver             # PDF + EPUB
bookwright/scripts/bookctl print               # 印刷版 PDF（按需单独生成与校验）
bookwright/scripts/bookctl make deliver --preview --no-font-merge   # 预览：写 dist/preview/、跳过字体焊接（约 1.5 分钟）
bookwright/scripts/bookctl llm-ask "解释 MVCC"  # 用配置的 provider 回答
bookwright/scripts/bookctl make check --timings  # make.py 原样透传
bookwright/scripts/bookctl doctor              # 依赖与环境
bookwright/scripts/bookctl settings            # 列出可写配置项
bookwright/scripts/bookctl settings set dist out   # 改配置（写回配置文件并重载）
bookwright/scripts/bookctl sync-templates      # 补齐缺失默认项/模板/语言包/基线种子并记录模板版本
bookwright/scripts/bookctl sync-templates --force  # 另用打包默认覆盖模板与语言包的默认管理键（保留书独有项）
bookwright/scripts/bookctl rebuild-book --book <书标识> --force  # 按打包默认重建当前书：只保留书名/目录/源码与 srcref 克隆，未带 --force 拒绝
```

等价的直接调用（CI/调试）：

```bash
bookwright/scripts/launch.sh cli status         # 书籍 + 配置 + LLM 状态
bookwright/scripts/launch.sh cli analyze        # 源码 → 手稿（digest → outline → chapters）
bookwright/scripts/launch.sh cli analyze-llm     # 同上，导读/小结由 LLM 起草
bookwright/scripts/launch.sh cli build          # 手稿 → 合并 Markdown + HTML
bookwright/scripts/launch.sh cli content-report # 产物与手稿全维度分析报告
python bookwright/src/python/audit/content_report.py --width 80  # 窄终端竖排折行版（--json 为结构化）
bookwright/scripts/launch.sh cli check          # 全部质量门禁
bookwright/scripts/launch.sh cli test           # 测试套件
bookwright/scripts/launch.sh cli deliver        # 按需：PDF + EPUB + 校验
bookwright/scripts/launch.sh cli llm-ask "解释 MVCC" --scenario summary
```

也可以直接调脚本（CI 里更常见）：

```bash
python bookwright/src/python/app/cli.py build
python bookwright/src/python/make.py check --timings
python bookwright/src/python/core/template_sync.py --check    # 只报是否过期（不写盘，过期退出 1）
python bookwright/src/python/core/template_sync.py --dry-run  # 预览将补齐项（不写盘）
python bookwright/src/python/core/template_sync.py --json     # 结构化摘要
python bookwright/src/python/core/rebuild_book.py --force     # 重建当前活动书（先确认保留项与刷新范围）
python bookwright/src/python/core/longform_rounds.py --chapter <章节文件> --section flows --rounds 2 --dry-run  # 长文起草/审稿/修复预览（只读报告）
python bookwright/src/python/app/cli.py longform-review  # 与 TUI 质量屏第 3 行（7-3，LLM 计费）/Web 按钮同一条有界只读审稿

```

## 选择书籍与版本

一份工具链可以服务多本书。选书有三个来源，优先级固定：

| 来源 | 写法 | 说明 |
| --- | --- | --- |
| 命令行 | `--book <书目录或书库内目录名>` | 显式指定，缺 `book.toml` 时退出码 2 并给出试过的路径 |
| 环境变量 | `BOOK_ROOT=<书目录>` | 子进程与脚本继承，`bookctl make …` 也用它 |
| 容器记录 | `books/.active` | 从当前目录向上找到书或容器后，容器内优先用它记录的书；gitignored，不影响各书配置 |
| 向上查找 | 无 | 从当前目录向上找最近的书或容器目录；容器里只有一本书时直接用它，多本且无选择时报错并列书目 |

```bash
bookwright/scripts/bookctl status --book ../other-book     # 看另一本书
bookwright/scripts/bookctl check --book ../other-book      # 检查另一本书
bookwright/scripts/bookctl analyze --edition abridged      # 一本书的某个版本
bookwright/scripts/bookctl make build --book ../other-book # 透传给 make.py
```

`--books-dir <目录>` 指向「装多本书的目录」，配合 `--book` 时可临时换书目目录；只给
`--books-dir` 而不给 `--book` 时：目录里只有一本就直接用它，有多本则列出「书名 [目录名]」
并退出码 2（不做猜测），一本都没有同样退出码 2。环境变量 `BOOKS_DIR` 与 `--books-dir`
等价，并且会覆盖 `book.toml [paths].library`。

`--edition` 选版本（`book.toml [editions]` 声明），缺省取 `default_edition`；
指向未声明的版本会报错并列出已声明的版本。产物、手稿、派生状态、体量基线都跟着
「书 + 版本」走，不同书之间互不覆盖。

## 只跑一部分，或只看耗时

```bash
bookwright/scripts/bookctl make check --only structure,doc_drift   # 只跑指定步骤
bookwright/scripts/bookctl make check --keep-going                 # 某步失败也继续，最后汇总
bookwright/scripts/bookctl make check --timings                    # 末尾再加一行总耗时
bookwright/scripts/bookctl make cover --full                       # 覆盖率含慢档（chromium/pandoc）
bookwright/scripts/bookctl make report                             # 六维评分（整改视图，不算门禁）
```

`--only` 接受 `make.py check` 运行时逐行打印的步骤名（`.. <名字>`），它与 `testplan.md`
登记的门禁同名；适合改一处看一处，提交前仍要跑全量。

## 基线与 `--update-baseline`

`books/<书标识>/baselines/` 是「已审现状」的账本：文件名即门禁名，内容是 `accepted` 列表、逐文件计数或
读数记录，统一带 `schema/gate/kind/keyed_by` 信封，并由 `base.json [baselines]` 声明文件名。

```bash
# 查账：形态、条数、更新日期、归属门禁；--check 报空账本/读不出/无门禁认领/旧文件名
python bookwright/src/python/manuscript/baselines.py [--check]

# 记账：在那道门禁上加参数，并写明理由（不同门禁的参数名略有差异）
python bookwright/src/python/audit/captions.py --update-baseline
python bookwright/src/python/audit/readability.py --update-baseline
python bookwright/src/python/audit/source_refs.py --update-baseline
python bookwright/src/python/audit/content_volume.py --update-baseline --reviewed-by "…" --reason "…"
```

规则：条目只许减少；手工编辑 JSON 会被下一次记账覆盖，也无法在 diff 里解释「为什么接受」。
`--check` 通过的判定是「每个账本都有门禁认领、都能读出、都不是空的」。

## 退出码

| 码 | 含义 |
| ---- | ------ |
| 0 | 成功 |
| 1 | 门禁失败（输出里会说明哪一道） |
| 2 | 用法/配置/环境错误（缺配置、缺依赖、provider 不可用） |
| 3 | 解释器不是项目 `.venv`（继承或设置 `BOOK_ALLOW_SYSTEM_PYTHON=1` 可放行） |

CLI 每次启动把选中的书登记到本次会话账本（子进程调用一并累计），退出时在日志末行写下
`LLM 本次应用启动到结束：…`（含 0 次调用也写 0 token 与费用）；TUI/Web 的同一份累计见
`how-to-use-tui.md`、`how-to-use-web.md`。

## 常用组合

```bash
# 只看某一批门禁
python bookwright/src/python/make.py check --only audit_links,doc_drift

# 构建（每步都会打印 `ok 名称（耗时s）`；--timings 再加一行总计）
python bookwright/src/python/make.py build
python bookwright/src/python/make.py build --timings

# 失败也继续跑完并汇总
python bookwright/src/python/make.py check --keep-going
```

## 与虚拟环境

启动器、`bookctl` 与 `scripts/python` 走 `scripts/_python.sh`：优先 `bookwright/.venv`（`$PYTHON` 可显式覆盖）；
`.venv` 缺失时先自动跑 `bootstrap.sh`（`BOOK_NO_AUTO_BOOTSTRAP=1` 可关），仍不可用且系统有 `python3`
就带提示回落到它，连 `python3` 都没有才报错；`BOOK_ALLOW_SYSTEM_PYTHON=1` 跳过自动 bootstrap 直接用系统解释器。
Windows 的 `.ps1` 包装走 `scripts/_python.ps1`，规则相同：`$env:PYTHON` → `.venv\Scripts\python.exe` →
自动 `bootstrap.ps1` → 带提示回落到 PATH 上的 `python`。
`make.py` 另守一条：`.venv` 存在时拒绝用别的解释器跑（退出码 3，`BOOK_ALLOW_SYSTEM_PYTHON=1` 可临时放行，
交付流程不用）。只有在没有 `.venv` 的机器上（例如 CI）才回落到你自己按 `requirements-dev.txt` 装好的那个解释器——
首次运行见 README 的「快速开始」。
