# 图片型图源（`assets/diagrams/`）

这个目录存**图片型图源**。ASCII 围栏图不需要进这里——它在正文里就是图。

## 命名

`fig-<章>-<序号>.svg`，与图注的图号一一对应（`**图 7-9: …**` → `fig-7-9.svg`）；附录用 `fig-a-<序号>.svg`。
图号只有一处权威：`meta/book.toml` 的图号规则与正文图注，文件名只是它的镜像。

## 正文里怎么写

图注在上、图源在下，两种写法并存，**同一个图号只能有一个图源进合并稿**：

```md
**图 7-9: H2 的 session 级锁竞争机制**

![图 7-9 H2 的 session 级锁竞争机制](assets/diagrams/fig-7-9.svg)
<!-- ascii-fallback -->
```text
（原 ASCII 图）
```
```

`<!-- ascii-fallback -->` 之后那段围栏是同一张图的文本形态。`book.toml [book] diagram_form` 决定哪一个进合并稿：
`image` 留图、`ascii` 留围栏（逐图想退回文本形态时，删掉图片那一行即可，不必动配置）。

## alt 的字符集

`alt` 里只能有中英文、数字、空格与连字符：`(`、`)`、`[`、`]` 会截断图片语法，`diagrams.py` 判 `ALT_CHARSET`。

## 约束

- 纯文本 SVG：可 diff、可评审；不得含 `<script>`、外部引用（`<image href="http…">`）、时间戳或随机 id——同一份源必须产出同一份字节。
- 单图体积上限 256 KB，超了拆图、不要压成一坨。
- 缺文件、大小写不符、后缀不在白名单（只收 `.svg`）：`links.py` 判红，`to_html` 在页面上写「缺图：<路径>」。
- 资产进版本库；`content_volume` 只统计章节 md，资产不计入体积基线。
