# 函数长度棘轮

> 设计要点。范围、验收与事实位在 `docs/managements/plan.md` 的对应条目。

## 目标

`function_length_warn` 一直只是提醒线，所以超过它的函数只增不减。把这批函数按文件记成
记录值，之后**只许降**：某个文件的计数比记录大就判红，并点名是哪个文件。

## 做法

- 读数只有一处：`lib/_file_length.functions_over()`。`audit/health.py` 的 `report health`
  与 `audit/file_length.py` 的判据都读它——两套扫描就是两个「长」的定义，改一处必分叉。
- 判据挂在 `audit/file_length.py` 上（它已经是 `make.py check` 的一步），阈值仍取
  `base.json [toolchain] function_length_warn`，60 行仍是**提醒线**：判的是「不比记录多」，
  不是「不许超过 60」。
- 记录写在 `books/<书标识>/baselines/function-length.json`，走 `lib/_baseline` 的同一套
  信封与路径解析（`gate=function_length`、`kind=counts`、`keyed_by=source-path`），逐文件
  一个计数，键是工具链相对路径（如 `src/python/audit/book_quality.py`），与 `coverage.json` 同形。
- 重记用 `audit/file_length.py --update-baseline`，与其它棘轮一致：重记是评审动作。
- 计数变小的文件不判红，只提示可收紧记录（`_baseline.ratchet` 的 `shrunk`）；基线缺失时
  只报读数、不判——那是「还没人评过」，不是「零」。

## 边界

- 只量 `src/python`（工具链源码树），与 `report health` 的清单同一个范围；测试与文档不在内。
- 不把 60 行改成阻塞线：函数的可测性靠拆函数与补测，靠阈值卡只会换来更大的函数换个写法。
- 阈值与容差仍来自配置，代码里只留一处回退值。
