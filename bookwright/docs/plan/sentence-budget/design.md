# 逐章句长红线：读数与判据

> 软件：bookwright — 源码分析成书工具 v0.8-dev
> 版本：v0.8-dev
> 定位：本主题的读数出处；动作与验收见同目录的 `plan.md`

**判据**：一条句子超过 `base.json [toolchain] long_sentence_chars` 就算长句，句界由 `lib/_mdutil.sentence_split_re()` 切；逐章读数取门禁输出，棘轮记在 `baselines/prose_chapters.json`，本文不转抄具体数字。
拆句只改句界、不改内容：标识符（`Class.method`、包名、字段名）、数字与单位、`file:line` 坐标、图号引用各出现且只出现一次，限定词与「可能 / 通常」一类不能删，不合并句子、不删从句。

判据从实测起，用棘轮收紧：先记录当前值，再谈红线；红线只许升不许降。
