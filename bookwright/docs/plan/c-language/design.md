# C 语言迭代设计：源码解析与成书

> **状态：分析器已具备并经真实 C 树（`data/tmp/c`）验证；** 调用边、单文件分章等见 `plan.md` §3。
>
> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**C 语言分析器的设计说明**——C 没有包声明时"包"按什么切、头文件与实现文件
> 怎么配对、`#include` 怎样变成依赖方向、哪些判据里还写着 Java 的后缀。不写排期与
> 逐项动作（看同目录 `plan.md`），不重复全书架构（看 `managements/technical.md`）。

---

## 0. 术语

| 术语 | 在此处的含义 |
| --- | --- |
| 分析器 | `src/python/ingest/languages/<lang>.py`，实现 `name` / `suffixes` / `analyze(root)` |
| 包（package） | 分析器输出的一级分组键；Java 是 `package` 声明，C 只能是目录 |
| 单元（unit） | 一个声明类型：`struct` / `union` / `enum` / `typedef`，对应 `Unit` |
| 头文件对 | 同一目录下同名的 `.h` 与 `.c`，前者是接口、后者是定义 |
| 源码坐标 | 手稿里的 `文件.c:行号`，由 `audit/source_refs.py` 核验新鲜度 |

---

## 1. 目标与非目标

**目标**：把 `base.json [sources] languages` 设为 `c` 后，一棵普通 C 源码树能走完
`digest.py → outline.py → chapters.py`，产出的 inventory 形状与 Java/Python 一致，
手稿里的 `foo.c:123` 坐标能被 `source_refs.py` 核验。

**非目标**：不做 C 的完整语法分析（不建 AST、不解析表达式）；不做宏展开；不解析
预处理分支；不追求头文件与实现的语义一致性判定；不改写作体例。

**硬约束**：只有 `.c` / `.h` 两种后缀进入统计（`.m`、`.mm`、`.hpp` 不算）；
同一棵树里 C 与 C++ 混放时只按配置的语言取值；分析器只读树，不写任何文件。

---

## 2. 现状事实

- **注册表即全部入口**：`ingest/languages/__init__.py` 的 `ANALYZERS` 收 java / python /
  rust / kotlin / go / c；`detect()` 由注册表反推后缀，`[sources] continents` 不用单独维护。
- **inventory 形状语言无关**（`_base.py`）：`{package: {path, summary, files, lines,
  depends_on, classes: [...]}}`，C 只需回答「怎样从一棵树填出这个形状」。
- **后缀是配置事实**：`data/config/base.json [sources] languages/suffixes` 是唯一来源，
  `lib/_defaults/base.json` 与脚手架各有一份，二者与注册表的一致性由用例钉住
  （注册一个新适配器就会让缺项判红）。
- **坐标按后缀取值**：`audit/*` 与 `manuscript/*` 的 `COORD_RE` 不再按 `.java:` 字面量
  匹配，改由 `[sources] suffixes` 拼出，C 的 `.c:` 因此同样可判。

## 3. C 的特殊处与取舍

| 问题 | C 的事实 | 本设计的取舍 |
| --- | --- | --- |
| 包怎么切 | 没有 `package` 声明 | 按**目录相对 `[sources].root` 的路径**切，`src/driver/...` → `driver`，根目录文件 → `root`；路径分隔符统一成 `.`（与其它语言键名同形） |
| 头与实现怎么归 | 一个 `.h` 常配一个同名 `.c` | 同目录同名文件归**同一包**；类型与函数单元跨 `.h`/`.c` 抽取，同名函数以头文件原型单元为准 |
| 依赖怎么来 | `#include "x.h"` / `#include <x.h>` | 只把**引号形式**映射到本树内的文件，转成包级 `depends_on`；尖括号（系统头）丢弃 |
| 什么算 public | C 没有 `public` 关键字 | 头文件声明的类型/原型与 `.c` 中非 `static` 的顶层函数定义（外部链接）算 public；`static` 函数与只在 `.c` 里定义的类型算私有 |
| 单元是什么 | 没有 `class` | `struct` / `union` / `enum` / `typedef` 各算一个单元（头文件原型也单独成函数单元），`.c` 顶层函数定义也进 `classes`，`kind` 取小写语言名 |
| api 怎么取 | 函数声明在头文件里，无头文件时定义即入口面 | `.h` 顶层函数原型 → `api`（只有原型时由单一 `header` 单元承载）；公开 `.c` 函数以自身名为 API，`api_lines` 填原型或定义行号 |
| 摘要怎么来 | 常见 `/* ... */` 文件头或结构体上方块注释 | 文件摘要只取首个代码前的首部注释首句，声明摘要取正上方注释首句；没有就是空串，**不编造** |
| 单元行数怎么算 | 类型/函数只占声明体 | `lines` 取声明跨度：花括号定义至配对 `}`，`typedef`与原型至顶层 `;`，函数定义至函数体 `}`；不复制整文件行数 |

---

## 4. 输出映射

```text
package   = 目录路径，'.' 连接，根目录为 'root'
path      = 目录相对 [sources].root 的路径
files     = 该目录下 .c/.h 的文件数
lines     = 这些文件总行数
summary   = 目录内最长的块注释首句（无则空串）
depends_on= {包: 引用次数}，来自引号形式的 #include，跨包才计
classes[] = struct/union/enum/typedef 各一项
  name / file / lines / public / kind / summary / api / api_lines / rel
```

`rel` 保持"相对源码根的路径"，`api_lines` 填头文件原型或公开函数定义的行号：摘录与坐标核验都靠它。
`classes[]` 还包括头文件原型与 `.c` 顶层函数定义（`kind="function"`）；同名函数头文件原型优先，
`static` 函数私有且 `api` 为空。文件摘要与单元摘要都不取体内注释。

---

## 5. 风险与回退

- **包粒度**：C 工程的目录层级常比 Java 深（`src/net/http/...`），按目录切会产生很多只有一个
  文件的包。章节映射（`book.toml [chapters.packages]`）由人指定，允许把多个包归一章，
  所以粒度问题在配置层解决，不引入"猜测合并"。
- **宏生成的结构体**：`DECLARE_STRUCT(x)` 之类看不到名字，抽不到就算缺，不用正则硬猜。
- **同一棵树的 C/C++ 混放**：`detect()` 只在显式未配置语言时用；配置了 `languages: ["c"]`
  就只读 `.c`/`.h`，C++ 文件不参与。
- **回退**：新增分析器与注册表行都是新增文件/新增行，删除即恢复原状；配置项
  `sources.suffixes.c` 未配置时其它语言行为不变。
