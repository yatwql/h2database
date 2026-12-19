# Rust 语言实施计划：真实源码树验收

> **状态：已完成**——Rust 分析器、黄金锁与真实树 `data/tmp/rust`（toydb）的确定性成书验收已完成：适配器缺陷已修复并重记黄金锁，确定性基准（7 章、2,927 非空行、1,089 坐标、1,033/1,033 坐标有效、覆盖 100%、`book_score` 100、门禁 10/10）。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**Rust 语言的能力、真实树读数与仍开缺口**。

---

## 1. 能力与真实树

- 分析器：`src/python/ingest/languages/rust.py`（后缀 `.rs`），已登记在 `ANALYZERS`；夹具 `src/test/fixtures/mini-rust` 与黄金锁 `src/test/fixtures/golden/rust-inventory.json`。
- 真实树（只读输入，**不入库**）：`data/tmp/rust`（toydb），提交 `386153f5c00cb1a88b1ac8489ae132674d96f68a`，Apache-2.0，工作区脏；排除 `target/` 后 49 个 `.rs` 文件、`wc -l` 15,501 行（分析器按 `换行+1` 合计 49 文件 / 15,550 行），12 个目录包（11 个生产包 + `tests` 测试包），170 个单元（38 enum / 59 struct / 14 type / 11 const / 11 trait / 36 function / 1 static；其中测试包 8 单元）。
- 黄金锁与合同测试：`src/test/test_languages.py`、`src/test/test_language_inventory_golden.py` 与 `src/test/test_meta_taxonomy.py` 全绿；适配器测试覆盖顶层函数单元、声明跨度与 API 归属、深度 0 项锚点、`#[cfg(test)]` 屏蔽、模块路径依赖、包摘要优先级与词法边界。
- 已实现：顶层 `fn`（含 `pub fn`、`const fn`、`pub(crate)`）成为 `function` 单元，逐项记录声明跨度行数（花括号/分号感知）与自 API/行号；类型单元 API 只取自身固有 `impl` 的公开方法与 trait 自身方法声明；只在花括号深度 0 识别项，`impl` 关联 `type`/函数内 `static` 不再成为幽灵单元，`struct`/`enum`/`trait`/`union`/`type`、`const`/`static` 与 `fn` 分类正确；`#[cfg(test)]` 标注的模块/项在解析前整体屏蔽；`benches/` 目录与 `tests.rs` 类文件名由通用 `_sourceclass` 测试分类识别；`use`/`pub use` 在去注释、去字符串、去测试块后的代码上解析，支持分组/多行与 `as` 别名，按 crate 根模块树（`lib.rs`/`mod.rs` 层级与 Cargo 包名）解析完整模块路径并映射到项目目录包，去掉自依赖，忽略宏路径（`crate::errinput`）、根类型导入（`crate::Widget`）、外部 crate 与测试导入；`//!` 与 `#![doc = "..."]` 作为包摘要，优先 `mod.rs`、其次 `lib.rs`/`main.rs`，多文件无模块入口时不拿首个文件冒充；词法支持嵌套块注释、字符字面量与生命周期区分、原始字符串、属性位于文档与声明之间仍能取到声明文档；`audit/source_refs.py` 保留可选路径、重复文件基名（如各目录 `mod.rs`）按路径后缀消歧，JSON 暴露 `ambiguous` 并与 `missing`/`offset`/符号漂移一起影响退出码；`core/book_benchmark.py` 将 `source_refs` 纳入基准门禁。

## 2. 真实树读数

确定性基准报告（`data/tmp/benchmarks/`，临时脚手架书跑完即删）：`metrics` 一致；7/7 章（11 个生产包全部有章归属，`tests` 测试包不占章）、2,927 非空行（叙述 1,606 / 代码 663）、179 小节、22 图、51 表（476 表行）、1,089 坐标（手稿散文 1,033 处 `.rs:` 引用，去重 464 处）；覆盖 100.0%（11 包 / 122 公开单元 / 191 API，缺口 0）；`source_refs` 1,033/1,033 有效（0 ambiguous / 0 missing / 0 offset）；`book_score` 100.0；门禁 10/10；平均句长 86.8、重复句比 0.4%、超长行 66、练习 4/章、章长 341–503、术语 0（生成书 `glossary.md` 为空）、坐标最少 104；总耗时约 2.0–2.1s，LLM 0 调用。`outline.py` 无异常；`structure.py --gate-level p0` 除未构建的 `dist/` 产物外 46/50 通过（基准协议不构建产物）。

## 3. 仍开缺口

- 调用提取只覆盖 `Type::function(` 关联函数形式，实例方法/模块函数调用边归 `plan-91` 的语言无关调用模型。
- `src::sql` 等仅含 `mod.rs` 再导出、无单元的包仍作为独立目录包映射到章，覆盖矩阵按公开包计。
- 基准门禁尚未包含 `structure.py` 构建产物检查（生成书协议不构建 HTML/合并稿），需在交付链路另行验证。

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/make.py test
bookwright/.venv/bin/python bookwright/src/python/audit/source_refs.py
bookwright/.venv/bin/python bookwright/src/python/core/book_benchmark.py --scaffold \
  --source data/tmp/rust --slug rust-toydb --language rust --generate deterministic
```

## 5. 事实位

`docs/plan/rust-language/`；分析器 `ingest/languages/rust.py`；黄金锁 `src/test/fixtures/golden/rust-inventory.json`；语料口径 `docs/managements/benchmark-rubric.md` §1.1。
