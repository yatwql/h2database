# 本书内容整改流程

> 这份文件属于**这本书**，不属于工具链。工具链只规定通用写法与门禁；这本书怎么改、先跑哪几步、
> 哪些读数记在哪，由这里写清楚。`bookctl new` 会生成一份骨架，改书时按需补充。

## 一、本书的门禁入口

- 全量：`scripts/check-book.sh`（这本书的内容门禁全集；CI 见 `book-boltdb-source-code-analysis-content.yml`）
- 工具链门禁不在本书范围内：它们是 `make.py check --category toolchain`

## 二、改一稿的顺序

1. **先看判据读什么**：`src/python/make.py check --only judgement_map` 列出每条门禁按行、按段落还是按句子读、
   把哪些字符当标记。按行读的门禁会被硬折行影响，认某个字符为标记的门禁会被「把那个字符改成别的标点」影响。
2. **改完先跑四问**（秒级）：`scripts/check-content-edit.sh`——事实有没有丢、术语定义有没有被拆走、
   图注与引用是否一致、有没有新增无据断言。
3. **再跑本书门禁全集**（分钟级）：`scripts/check-book.sh --no-build`。
4. **回归改原文，不重记基线**：只有判据口径本身变了才重记，并在台账写明是哪一种。

## 三、内容改动的工具

- 折行：`src/python/manuscript/wrap_lines.py`（只插换行，断点避开行内代码／粗体／链接／列表项／图注）
- 拆长句：`src/python/manuscript/split_long.py`（子句边界改句号，每条只改一个字）
- 两个工具写完都会打印「先跑 check-content-edit」，按它走，不要手工下刀。

## 四、本书的读数与基线

- 记录值在 `baselines/`，各自的重记命令见 `docs/managements/technical.md` §4.5 的判据读物表
- 记录值偏离实测超过 `[toolchain] baseline_drift_pct` 时，门禁会打印「复核：」，那是要人看的地方
