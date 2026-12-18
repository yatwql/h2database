# 多章规划：设计与实施计划（plan-105）

> **状态：已完成**——首次分析按源码清单规划多章；LLM 给出结构化章节建议，失败回退确定性分组；写回 `book.toml [chapters*]` 后由 outline/chapters 生成多章骨架。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**新书章节规划**的问题、方案、契约与验收。

---

## 1. 问题与目标

### 现状
脚手架只生成一个占位章节，`[chapters.packages]` 为空，首次 `analyze`
把发现的全部源包塞进第一章。对多包工程，书从结构上就只有一章；即使 `analyze-llm`
润色导读/小结，也无法形成章节层级。

### 目标
1. 新书首次 ingest 在 digest 后、outline 前生成章节计划：2–6 章（包足够多时）；
2. 每章有唯一文件名、标题、编号、一句 blurb 与包归属，且包不跨章重复；
3. 允许 LLM 依据包清单提出计划（标题/简介/归属），但清单是事实、LLM 只能组织；
4. LLM 不可用、超时或返回不合法 JSON 时自动回退确定性分组，不阻塞成书；
5. 只影响**首次占位书**；已有书稿的章节映射不被静默改写。

### 非目标
- 不在本项内拆分单个源包（当前归属模型是包级单一 Owner；把 `bolt` 一个包拆成多个章
  需要单位/文件级归属模型，另立计划）；
- 不覆盖 `book.toml` 中与章节无关的配置表；
- 不生成正文内容（正文由 chapters/chapter_body 与 plan-104 的小节精读负责）。

## 2. 约束与既有模型

- 章节归属的唯一权威是 `book.toml [chapters.packages]`；`outline.ownership_conflicts`
  要求一个包只属于一章，`[chapters.titles/numbering/coverage/blurbs]` 与
  `[chapters] files` 必须同步。
- 包清单来自 `state/source-inventory.json`：每包含 `files`、`lines`、`summary`、
  `key_classes`。测试包（`*_test`、`tests`、`test_*`）不进入章节计划，避免测试代码
  占据正文章节；若过滤后为空则退回全部包。
- 提示词属于书/语言包：`[llm.prompts].plan` → 语言包 `prompts.plan` → 内置英文兜底；
  场景复用 `chapter-draft`。
- 触发条件与 `actions._fresh_placeholder_book()` 相同：没有 `source-inventory.json`
  且章节文件带 `scaffold:placeholder` 标记。

## 3. 方案对比

| 方案 | 优点 | 代价 | 结论 |
| --- | --- | --- | --- |
| A. 包级分章（本项） | 不改归属模型与门禁；与既有 outline/chapters 完全兼容 | 单包大工程只能一章 | **采用** |
| B. 单位/文件级切片 | 单包也可多章 | 需改 ownership、outline、chapter_body、引用与门禁模型 | 单独立项 |
| C. 永远单章 + 更长 LLM 正文 | 实现最小 | 仍是单章书，结构不成立 | 不采用 |

## 4. 详细设计

### 4.1 流程位置
`actions.analyze` 首次占位书顺序：
`digest.py → chapter_plan.py [--llm] → outline.py → chapters.py → cover.py → content_volume.py`。
`chapter_plan` 只读 `state/source-inventory.json` 与 `book.toml`，写回 `book.toml` 与
删除旧占位章文件（仅当文件含 `scaffold:placeholder`）。已有书（无占位条件）不经过本步。

### 4.2 输入与确定性分组
- 从清单取包并按 `lines` 降序；
- 过滤测试包：`^([/.]|^)(tests?|test_...|..._test)$`；全被过滤时使用全部包；
- 每包一章；多于 6 个包时按总行数约 1/6 阈值合并为不超过 6 章；
- 输出 `{slug,title,blurb,packages}`：`slug` 由序号+包名清洗得到，
  `title` 默认包名（多包合并时 `"<首包> 及相关包"`），`blurb` 取首包摘要（≤80 字）。

### 4.3 LLM 计划契约
- 传给提示词 `{packages}`：包名、files、lines、前 4 个类名、summary（截断 120 字）；
- 要求只输出 JSON 数组，每项 `{"slug","title","blurb","packages"}`；
- 校验（`_validate_plan`）：
  - 顶层必须是非空数组、每项是对象；
  - 只接受清单内的非测试包，重复包只保留首次出现；
  - 被接受的包必须恰好覆盖全部允许包（漏包/额外包→拒绝计划）；
  - `slug` 清洗且唯一，冲突时加 `序号-` 前缀；
  - 标题/简介去空白并限长；拒绝则回退确定性分组。
- LLM 调用异常、非 JSON、空数组都只打印告警并回退，不使 ingest 失败。

### 4.4 `book.toml` 写回
- 定位 `[chapters]` 到下一个非 `chapters.*` 一级表之间，整块替换为：
  `[chapters]`（`ladder` 保留旧值）、`files`（cover + 按序 `ch-<slug>.md`）、
  `front_glob`/`back_glob`、`[chapters.titles]`、`[numbering]`、`[coverage]`、
  `[packages]`、`[blurbs]`（键为章号字符串）；
- 表外内容（`[sections]`、`[llm]`、`[llm_tasks]`、`[sources]` 等）原样保留；
- 旧的 `[chapters.generated_blocks]` 属于旧章节名，不保留；
- 旧章节文件不是新计划成员且仍为占位稿时删除，用户已写正文的文件不动。

### 4.5 报告
标准输出打印计划来源（`LLM` / `确定性分组`）、章数与每章标题及包名；LLM 失败告警走
stderr；`actions.analyze` 在 `--llm` 时额外报告真实调用次数（读 `llm-usage.jsonl` 增量，
plan-104）。

## 5. 失败与边界
- 无 inventory / 坏 JSON / 空包：返回明确中文错误或跳过（空包跳过、不写 book.toml）；
- 所有包都是测试包：退回全部包，至少生成一章；
- `book.toml` 无 `[chapters]`：报错退出，不破坏文件；
- LLM 给的标题/简介含换行或控制字符：经 `strip`/限长，写入时由 `json.dumps` 转义。

## 6. 验收与测试
- 确定性分组：测试包被排除、按包分章、超过 6 包合并；
- LLM 校验：合法 JSON 接受；漏包/非法 JSON 被拒并回退；重复 slug 被唯一化；
- 写回：新章文件/归属/标题/blurb 正确，旧占位章被替换，`[sections]`/`[sources]`
  原样保留，`ladder` 保留；
- 主流程：无 inventory 返回 2；fixture 清单运行后 `book.toml` 含新章名；
- 集成：占位书 `analyze(use_llm=True)` 调用顺序含 `chapter_plan.py --llm`，随后
  `chapters.py --llm --force`；
- 回归：既有非占位书不触发规划（actions 既有用例保持）。

## 7. 命令
```bash
bookwright/.venv/bin/python bookwright/src/python/ingest/chapter_plan.py --llm
```

## 8. 实施记录
- 代码：`src/python/ingest/chapter_plan.py`、`src/python/core/actions.py`、
  `src/python/lib/_llm_prompts.py`、语言包 `prompts.plan`、`_entries.STANDALONE`。
- 测试：`src/test/test_ingest_chapter_plan.py`、`test_core_actions_dispatch.py`。
- 补充（单包拆分与重规划）：单包按类单元拆成最多 4 章（选择器 `包@单元`）；
  `outline` 按选择器过滤 `key_classes`/行数并判定全包与选择器冲突，
  `content_depth`/`figureblocks`/`chapter_body` 兼容选择器；新增 `replan-chapters`
  动作（CLI `bookctl replan-chapters`、TUI 源屏第 3 行、`p`，需确认），
  重写前备份旧章节。
