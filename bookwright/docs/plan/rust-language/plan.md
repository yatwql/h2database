# Rust 语言实施计划：真实源码树验收

> **状态：已完成**——Rust 分析器、黄金锁与真实树 `data/tmp/rust`（toydb）的确定性成书验收已完成：
> 适配器缺陷已修复并重记黄金锁，最新 `rust-toydb-r7` 两次独立复跑指标一致（7 章、2,927 非空行、
> 1,089 坐标、1,033/1,033 坐标有效、覆盖 100%、`book_score` 100、门禁 10/10）。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**Rust 语言的动作与判据**——现有能力、真实树读数、适配器修复与仍开缺口。

---

## 1. 现状与真实树

- 分析器：`src/python/ingest/languages/rust.py`（后缀 `.rs`），已登记在 `ANALYZERS`；
  夹具 `src/test/fixtures/mini-rust` 与黄金锁 `src/test/fixtures/golden/rust-inventory.json`。
- 真实树（只读输入，**不入库**）：`data/tmp/rust`（toydb），提交
  `386153f5c00cb1a88b1ac8489ae132674d96f68a`，Apache-2.0，工作区脏；排除 `target/` 后
  49 个 `.rs` 文件、`wc -l` 15,501 行（分析器按 `换行+1` 合计 49 文件 / 15,550 行），
  12 个目录包（11 个生产包 + `tests` 测试包），170 个单元（38 enum / 59 struct / 14 type /
  11 const / 11 trait / 36 function / 1 static；其中测试包 8 单元）。
- 黄金锁与合同测试：`src/test/test_languages.py`、`src/test/test_language_inventory_golden.py`
  与 `src/test/test_meta_taxonomy.py` 全绿；适配器测试覆盖顶层函数单元、声明跨度与 API 归属、
  深度 0 项锚点、`#[cfg(test)]` 屏蔽、模块路径依赖、包摘要优先级与词法边界。

## 2. 适配器修复

1. **P0 顶层函数单元与声明跨度**：顶层 `fn`（含 `pub fn`、`const fn`、`pub(crate)`）成为
   `function` 单元，逐项记录声明跨度行数（花括号/分号感知）与自 API/行号；类型单元 API 只取
   自身固有 `impl` 的公开方法与 trait 自身方法声明，不再把同文件所有 `pub fn` 挂到每个单元、
   也不再让每个单元重复整文件行数（修复 `encoding/bincode.rs`、`sql/execution/*.rs`、
   `sql/planner/optimizer.rs` 等）。
2. **P1 项锚点与种类**：只在花括号深度 0 识别项，`impl` 关联 `type`/函数内 `static` 不再成为
   幽灵单元；`struct`/`enum`/`trait`/`union`/`type`、`const`/`static` 与 `fn` 分类正确。
3. **P1 测试屏蔽**：`#[cfg(test)]` 标注的模块/项在解析前整体屏蔽，测试 `Runner` 类型、imports、
   `panic!`/`assert*!` 与调用不再进入生产单元/事实/依赖；`benches/` 目录与 `tests.rs` 类文件名
   由通用 `_sourceclass` 测试分类识别。
4. **P1 依赖解析**：`use`/`pub use` 只在去注释、去字符串、去测试块后的代码上解析，支持分组/多行
   与 `as` 别名；按 crate 根模块树（`lib.rs`/`mod.rs` 层级与 Cargo 包名）解析完整模块路径，
   映射到项目目录包并去掉自依赖；宏路径（`crate::errinput`）、根类型导入（`crate::Widget`）、
   外部 crate 与测试导入被忽略。
5. **P1 包摘要**：支持 `//!` 与 `#![doc = "..."]`；包摘要优先 `mod.rs`，其次 `lib.rs`/`main.rs`，
   多文件而无模块入口文件时不拿首个文件的 `//!` 冒充包职责。
6. **词法边界**：嵌套块注释、字符字面量与生命周期区分、原始字符串；属性位于文档与声明之间时
   仍能取到声明文档。
7. **坐标核验**：`audit/source_refs.py` 的引用保留可选路径，重复文件基名（如各目录 `mod.rs`）
   按路径后缀消歧；JSON 暴露 `ambiguous` 并与 `missing`/`offset`/新符号漂移一起影响退出码；
   `core/book_benchmark.py` 将 `source_refs` 纳入基准门禁。

## 3. 真实树验收读数

命令（临时脚手架书跑完即删，报告留在 `data/tmp/benchmarks/`）：

```bash
.venv/bin/python src/python/core/book_benchmark.py --scaffold \
  --source data/tmp/rust --slug rust-toydb-det1 --language rust \
  --generate deterministic --out data/tmp/benchmarks/rust-toydb-det1.json
```

最新两次独立复跑报告 `data/tmp/benchmarks/rust-toydb-r7-a.json` 与 `rust-toydb-r7-b.json`：
`metrics` 逐项一致；7/7 章（`src::storage`、`src::raft`、`src::encoding + src::bin`、
`src + src::sql::planner`、`src::sql::engine + src::sql::execution`、`src::sql::parser`、
`src::sql::types + src::sql`，11 个生产包全部有章归属，`tests` 测试包不占章）、2,927 非空行
（叙述 1,606 / 代码 663）、179 小节、22 图、51 表（476 表行）、1,089 坐标（手稿散文
1,033 处 `.rs:` 引用，去重 464 处）；覆盖 100.0%（11 包 / 122 公开单元 / 191 API，缺口 0）；
`source_refs` 1,033/1,033 有效（0 ambiguous / 0 missing / 0 offset）；`book_score` 100.0；
门禁 10/10（含 `source_refs`；`longform_rounds` 无报告不参与）；`metrics.quality` 读数：重复句比
0.4%、平均句长 86.8、超长行 66、练习 4/章、章长 341–503、术语 0（生成书 `glossary.md` 为空）、
坐标最少 104；总耗时约 2.0–2.1s，LLM 0 调用。`outline.py` 无异常；`structure.py
--gate-level p0` 除未构建的 `dist/` 产物外 46/50 通过（基准协议不构建产物）。

## 4. 命令

```bash
.venv/bin/python src/python/make.py test                              # 分析器与用例
.venv/bin/python src/python/audit/source_refs.py                      # 坐标核验
.venv/bin/python src/python/core/book_benchmark.py --scaffold \
  --source data/tmp/rust --slug rust-toydb --language rust \
  --generate deterministic                                            # 真实树基准
```

## 5. 仍开缺口

- 调用提取仍只覆盖 `Type::function(` 关联函数形式，实例方法/模块函数调用边归 `plan-91` 的
  语言无关调用模型；
- `src::sql` 等仅含 `mod.rs` 再导出、无单元的包仍作为独立目录包映射到章，覆盖矩阵按公开包计；
- 基准门禁尚未包含 `structure.py` 构建产物检查（生成书协议不构建 HTML/合并稿），需在交付链路
  另行验证。
