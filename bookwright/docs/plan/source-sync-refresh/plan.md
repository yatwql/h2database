# plan-140：源码更新后的手稿同步刷新（1-2/1-1）

> **状态：已完成**——`core/source_sync.py` 已接入 `core/actions.py`（`analyze-refresh`/`analyze-llm` 后置阶段），`_source_root()` 使用 `_config.source_tree("src_main")` 并补真实解析回归（`rf-442`）；`folder.md`/`testplan.md` 判据已登记；BoltDB 样张（H2 已冻结，不实验）`source_sync` 幂等 `ok`、`figure_facts/content_depth/source_refs` 全通过，TUI 链路崩溃修复已验证。——源码树更新后，普通用户按 `1-2`（更新书稿）应同步刷新所有依赖源码的手稿内容；当前只刷新 `<!-- generated:... -->` 事实块，手写源码摘录、图的 `源：/省略：` 与正文坐标、术语表未同步，导致上游 H2 更新后仍残留 `figure_facts`/`content_depth` 等失败。
>
> 版本：v0.10-dev
> 定位：把“源码更新 → 手稿同步”做成 `1-2`（及 `1-1` 后置）的完整动作，而不是要求用户手动跑多个工具。

## 现状

- TUI `1-2` 走 `core/actions.py` 的 refresh 路径，只刷新生成标记块；`manuscript/excerpt.py`、`manuscript/figure_provenance.py`、术语/引用坐标更新不在该链路中。
- 对 H2 合并上游源码更新后：手写摘录出现 `content_depth` EXCERPT 漂移、图的 `源：` 区间漏标声明（`figure_facts`）、部分术语/前置引用与引用坐标过期；直接盲用 `excerpt.py --repair` 会改坏引用区间，不能作为用户级刷新方案。
- 当前刷新结果没有把“仍无法自动修复的源依赖项”以统一清单返回给用户，失败只在后续门禁暴露。

## 动作

1. **统一源同步流水线**：在 `core/actions.py` 的 `analyze-refresh` / `analyze-llm` 后置链路（覆盖 TUI `1-2`、`1-1` 与 CLI）增加“源同步”阶段，按顺序：
   - 刷新生成事实块（现有能力）；
   - 对每章手写源码摘录按引用的源文件/符号/行号重定位并校验上下文（不可盲改区间；无法重定位的保留并报出）；
   - 按当前源码与图内声明重算图 `源：/省略：` 与正文源码坐标（保留手绘图语义，不覆盖人工 `示意：`）；
   - 补全/更新术语表与跨章前置引用；
   - 运行相关内容校验汇总：成功项计数 + 无法自动修复项清单（文件/图/摘录/符号），失败时让用户知道下一步，而不是只抛门禁。
2. **安全与边界**：只改源码派生的摘录/坐标/来源/术语事实，不改人工叙述；无源码树或无对应源文件时跳过并报告；工具链不写死书/仓专名；有备份/幂等（重复刷新不产生 diff）。
3. **回归与验证**：用夹具覆盖摘录重定位、图 `源：/省略：` 更新、术语补全、无法修复项报告与幂等；在已冻结 H2 之外改用 BoltDB 验证样张执行 `1-2` 同路径，使 `figure_facts`/`content_depth` 清零并保持 `book_consistency`、内容门禁通过。

## 验收

- 普通用户仅按 TUI `1-2`（或 CLI 对应刷新动作）即可在源码更新后同步手稿摘录、图源/坐标、术语与前置引用；重复执行产生相同结果且不改人工叙述；
- BoltDB 样张经该动作后 `figure_facts`、`content_depth`、`source_refs`、`book_consistency` 等源依赖门禁通过；
- 无法自动修复项有明确清单与位置；新增动作/测试登记进 `folder.md` 与 `testplan.md` 相应判据；相关单测与内容门禁通过。

## 前置

无。

## 事实位

`docs/plan/source-sync-refresh/`；受影响/相关入口 `src/python/core/actions.py`、`src/python/core/ingest_report.py`、`src/python/manuscript/excerpt.py`、`src/python/manuscript/figure_provenance.py`、`src/python/ingest/back_glossary.py`、`src/python/audit/{figure_facts,content_depth,source_refs}.py`；当前样张漂移记录见 `bookwright/books/h2-source-code-analysis/` 与 `bookwright/logs/`。
