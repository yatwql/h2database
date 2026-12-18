# 多章规划实施计划

> **状态：已完成**——新书首次分析时按清单规划章节：有 LLM 时让 LLM 给出章节/标题/简介/包归属，失败或未启用时按非测试包确定性分组；写入 `book.toml [chapters*]` 后由既有 outline/chapters 生成多章手稿。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**多章规划**的动作与验收。

---

## 1. 现状

新书脚手架只生成一个占位章节，首次分析把全部包塞进单章；即使启用 LLM 也只有一章，无法形成书籍章节结构。

## 2. 动作

新增 `src/python/ingest/chapter_plan.py`，在首次 ingest 的 digest 与 outline 之间运行：

- 从源码清单按非测试包分组（多包一间一章，超过 6 章按规模合并）；
- `--llm` 时用书籍语言包的 `plan` 提示词让 LLM 给出 JSON 章节计划，校验包恰好归属一次，否则回退确定性分组；
- 替换 `book.toml` 的 `[chapters]` 块（files/titles/numbering/coverage/packages/blurbs），并清理不再使用的占位章节文件；
- `actions.analyze` 在首次占位书路径调用此步，并向其传递 `--llm`。

## 3. 验收

- 首次分析生成多章而不是单章；每章包映射唯一、标题/编号/blurb 齐全；
- LLM 计划非法或不可用时不影响生成，回退确定性分组；
- 单元测试覆盖确定性分组、LLM 校验、TOML 重写与主流程。

## 4. 命令

```bash
bookwright/.venv/bin/python bookwright/src/python/ingest/chapter_plan.py --llm
```
