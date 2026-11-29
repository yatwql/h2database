# 编辑要素回灌：实施计划

> **状态：已收口**——三种形态都由骨架带出，起草契约也有了列表形态；试验书目上量到
> `learning_goals ≥ 3`、`code_listings ≥ 1`、`term_pairs ≥ 1`。
>
> 软件：bookwright — 源码分析成书工具 v0.2
> 版本：v0.2
> 定位：**动作与验收**——先把形态写进骨架，再把同一套形态写进起草契约。设计看同目录 `design.md`。

---

## 1. 前提

- `lib/_editorial.PRESETS` 给出元素名与三档下限，`audit/editorial.py` 的 `ELEMENTS` 给出计数形态；
  两者是「数什么」的唯一定义。
- 语言包 `data/language/<code>.json [sections]` 有 `goals` / `summary` / `pitfalls` 三个键，
  `[chapters.packages]` 与 `data/state/source-inventory.json` 给出每章的包、类与坐标。
- 判据只读手稿与配置，本例只改生成侧：本书的手稿与 `data/baselines/editorial.json` 都不动。

## 2. 阶段

### 阶段 1：骨架带上三种形态

1. `ingest/chapters.py` 在章首引用块里写出「章节要点」条目（标签取语言包 `sections.goals`
   的显示名），条数取该章的包数与关键类数，每条点名一个包或一个入口。
2. 每个点的深读小节里放一条围栏源码：正文由 `manuscript/excerpt.py` 按清单里的坐标取真实行，
   骨架只放坐标，不手抄代码。
3. 「术语对照」小节对术语表 `[aliases]` 里有英文原名的条目写成 `中文（English）`，其余保持现写法。

**通过条件**：在试验书目上新生成一章（先用 `--dry-run` 看形态），`audit/editorial.measure_files`
对该章量出 `learning_goals ≥ 3`、`code_listings ≥ 1`、`term_pairs ≥ 1`；本书手稿字节不变（骨架只对
新生成的章生效）。

**已做**：`chapters.py` 的章首块写出「学习目标」条目（标签取语言包 `sections`，一条一个包，包少时
用类型补到 3 条）、一条由 `lib/_excerpt` 按清单里 `key_classes[].rel` + `api_lines` 取真实行的源码围栏
（取不到就不放，不手抄）、以及术语表反查出的 `中文（English）` 对照（别名对排在列表前面，否则被 8 条上限挤掉）。
实测第 7 章：`learning_goals` 4 条、`code_listings` 1、`term_pairs` 1。

### 阶段 2：起草契约

**已做**：`[llm_tasks]` 加 `single_paragraph = false` 的列表形态（本书把 `summary` 切到这一形态，上限 600 字）；
`prose()` 按任务收口——单段任务照旧压平，列表任务保留 `- ` 起行；契约拒绝列表稿里的标题与围栏。

1. `[llm_tasks]` 增一个条目形态的任务（小结与检查清单），与单段任务分开：允许列表符号，
   仍禁止标题、表格与围栏。
2. `prose()` 按任务的形态收口：单段任务照旧压平，条目任务只剥标题与围栏，保留 `- ` 起行。
3. 语言包 `prompts` 里写明该任务要写的要素（每条带坐标或符号），不复述门禁清单。

**通过条件**：起草出的小结在 `audit/editorial.py` 的 `key_points` 上给出等量条目（不再被压成一段）；
契约的违约回退仍落到确定性文本；`make.py check` 与 `make.py build` 全绿。

## 3. 命令

```bash
books/.venv/bin/python books/src/python/ingest/chapters.py --dry-run   # 骨架会写出什么（已有正文章只报跳过）
books/.venv/bin/python books/src/python/audit/editorial.py              # 七个要素的逐章读数
books/.venv/bin/python books/src/python/make.py check --only editorial
books/.venv/bin/python books/src/python/make.py build
```

## 4. 回退

骨架与契约分开提交：骨架的改动只影响新生成的章，回退一次提交即恢复；起草契约的条目任务默认
不启用，关掉任务名即回到单段。判据、基线与本书手稿不受影响。
