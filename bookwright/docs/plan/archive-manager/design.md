# 归档副本：列、删

> 软件：bookwright — 源码分析成书工具 v0.9-dev
> 版本：v0.9-dev
> 定位：本主题的读数与判断出处；动作与验收见同目录的 `plan.md`

**实测**：`data/archive/<书>/<YYYY-MM-DD>/` 现在有 13 份日期目录、281 MB（`manuscript/` 加 `dist/`），
由 `make.py build` 里的 `manuscript/archive.py` 每次构建写一份，按 `base.json [archive] retention_days`
（45 天）清理。三个入口此前**都没有**归档入口：CLI 的动作表、TUI 的书架屏、Web 页都没有它，operator
只能开着文件管理器去数目录。

**判据**：三处入口都能列出当前书的归档副本（日期、含手稿还是产物、文件数、占用、保留天数）；
都能把某一份移进 `<archive>/<书>/.trash/<日期>-<时间>/`——移而不是 `rmtree`，与快照同一条规矩，
一份误删应当只值一次 `mv`。删除不需要 `force`：日期只出现一次，没有同名可覆盖。

**归属**：目录与策略的走读在 `lib/_archive.py`（写方 `manuscript/archive.py` 与管理方
`core/archives.py` 分属两层、不能互相导入，所以共用这一份）；判断在 `core/archives.py`；
渲染在 `app/cli.py`、`app/tui_archives.py`、`app/web.py`。
