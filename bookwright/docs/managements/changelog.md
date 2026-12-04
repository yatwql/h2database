# 变更日志

格式基于 [Keep a Changelog](https://keepachangelog.com/)。

> 软件：bookwright — 源码分析成书工具 v0.5
> 版本：v0.5
> 定位：**版本变更记录，只留当前开发段**——写“变了什么”；问题编号与修复细节见
> `review-findings.md`，设计理由见 `technical.md`。已发布版本由 git 标签保留。

---

## [0.6] - 开发中（未发布）

### 变更

- **书按目录分组**：`books/<书标识>/` 下是 `meta/`（身份）、`manuscript/`、`baselines/`、`state/`、`srcref/`、`cache/`、`dist/`、`tmp/`；树级保留 `data/{config,language,templates,snapshots,archive,releases}` 与 `logs/`（日志要能记录「这本书加载不了」）。判据集中在新增的 `lib/_books.py`，`_config.BOOK_ROOT` 与 `TOOLCHAIN_ROOT` 从此是两个不同目录；`[paths] books` 指容器，多本书必须 `--book <书标识>`。
- **基线归书**：`baselines/` 从树级搬进书里，`baseline_path()` 一处决定位置；评审人判据收敛到 `lib/_baseline.reviewer_problem()`——`reviewed.by` 只收承接责任的人，`generated_by` 记 `worker`／`ci`，机器照常跑、责任不落空。
- **交付变快**：`to_pdf` 的大纲不再自己扫一遍页文本（`outline` 26.6s → 9–10s），焊接的采纳证据改用同一份页文本缓存（`weld` 38s → 19.7s）；`weld.rewrite`／`weld.save` 分开读数，证明增量保存只值 0.6s。同一份 HTML 的 `deliver --only to_pdf` 由 132.4s 降到约 112s。
- **印刷版选紧档**：`layout_print_lead_target 0.34`、`layout_print_chars_per_line 18`，821 页 / 6,336,148 B / `DENSITY` 1.39x / `CODE_LEAD` 1.11x；放弃的 `0.40 / 22` 是 831 页，两档都在判据区间内。
- **Ctrl+C 是停止而不是崩溃**：`_errors.run` 返回 130 并只打一个换行，TUI 的菜单循环、动作调用与 y/N 确认各自兜住；一次请求不再变成 traceback。
- **门禁不再说假话**：`plan_coverage` 判红「待处理的行自称已修复」「已移进已修复却没有证据」；`test_redundancy` 不再把端到端套件误判成冗余（调用 `main(`／`subprocess` 的套件不参与子集比较）；`to_pdf` 的内容起始页读数不再越界，异常消息带上类型与位置。
- **CI 能给出结论了**：运行不再互相取消（`cancel-in-progress: false`），Windows job 用 `BOOK_TEST_WORKERS=1` 绕开 xdist 死锁，slow job 装 epubcheck 让 P1 的阅读侧判据真的跑一次。
- **通稿进模板**：每章/每篇末尾的术语参考行（10 个文件逐字重复）与阅读指南开篇收进 `templates.toml`，正文只留 `{{…}}`；章节骨架仍由语言包生成，书的判断不进模板。
- 台账补记 `rf-185`…`rf-192`：slow 档「第二本书」夹具、epubcheck 未执行、评审人机器名、outline 重复抽取、weld 未拆账、交付日志（前提不成立）、印刷版偏松（归入 `plan-36`）、子集判据误判。

## 归档
- [`archived_changelog.0.1.md`](../archive/v0.1/archived_changelog.0.1.md) — 0.1
- [`archived_changelog.0.2.md`](../archive/v0.2/archived_changelog.0.2.md) — 0.2
- [`archived_changelog.0.3.md`](../archive/v0.3/archived_changelog.0.3.md) — 0.3
- [`archived_changelog.0.4.md`](../archive/v0.4/archived_changelog.0.4.md) — 0.4
- [`archived_changelog.0.5.md`](../archive/v0.5/archived_changelog.0.5.md) — 0.5
- [`archived_changelog.0.6.md`](../archive/v0.6/archived_changelog.0.6.md) — 0.6
