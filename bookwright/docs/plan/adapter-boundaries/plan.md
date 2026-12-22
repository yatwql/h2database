# 多语言适配器边界补齐（plan-124）

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**多语言适配器边界补齐**——本文只定义目标、动作与验收，不记设计细节。
>
> **状态：进行中**——适配器边界缺口与回归测试已落地；真实语料基准尚未重跑，故保持进行中。

## 现状

Rust 调用提取覆盖路径限定关联调用、模块限定函数与 turbofish，但不提取实例方法与裸函数调用；Java 覆盖嵌套/抽象方法、Builder 接收者、文本块与字段接收者，不做构造器/静态工厂链式推断；C 覆盖调用边、测试/非生产头文件隔离与私有类型可见性，单文件分章与占位等属呈现层限制；Python 覆盖条件/嵌套导入与包前缀解析，歧义后缀不猜测。

## 已落地能力

- **Rust**：调用提取覆盖路径限定关联调用（`crate::core::Type::method(`）、前置与后置 turbofish（`Type::<T>::method(`、`Engine::method::<T>(`、`crate::core::run::<T>(`）以及带嵌套括号/分号/箭头泛型参数的类型（`Type::<[u8; 4]>::new(`、`Type::<fn() -> u8>::method(`）、模块限定函数（`crate::core::run(`）、`self`/`super` 路径，并跳过 `Self` 与递归自调用；再导出模块包与空 `.rs` 包保留独立包键、依赖解析与空单元事实。
- **Java**：抽象/接口方法声明不再借用下一个方法的方法体；嵌套类型方法不再混入顶层单元 API，并作为声明进入调用索引；类型化局部变量、字段与参数接收者（Builder 风格）映射到其声明类，支持 `this.field.method()` 及注解/包限定字段声明（`@Inject private Builder field;`、`private com.acme.Builder field;`）；文本块内的注释标记不再被当作规则注释或代码，文本块内的 `assert` 行不再记为不变量且保留真实 assert 消息。
- **C**：调用扫描按函数体字符区间跨行匹配并跳过函数声明头；预处理宏定义名与 `assert` 不再误记为调用；`header_surface` 按与 `analyze` 相同的 `_sourceclass` 规则跳过测试/非生产头文件，测试头不再把生产私有类型抬成公开或吞掉生产函数；私有类型保持 `public=false` 且不进公开面，0 字节源文件仍形成空单元包。
- **Python**：条件/嵌套导入（`try`/`if`/函数内）计入依赖；按布局前缀剥离后的唯一包后缀解析项目归属，歧义后缀不猜测；配置 `package_prefix` 的导入可回退解析。
- **夹具与测试**：新增上述边界的适配器回归用例（含 Rust 后置 turbofish/嵌套泛型参数、C 测试/非生产头文件隔离、Java 文本块 assert 与注解/限定字段/`this.field` 接收者），并同步更新 `c-inventory`、`java-inventory`、`java-rules`、`java-edge`、`python-inventory`、`rust-inventory` 黄金夹具。

## 仍开缺口（明确产品限制）

- Rust 仅提取带 `::` 路径限定的调用（关联函数记 `Type.method`，模块限定函数记函数名）；实例方法（`value.method()`）与裸函数调用（`func()`）不在当前语言无关调用模型形状内。
- Java 构造器、静态工厂链式返回类型（`Type.builder().chain()`）不做数据流类型推断，只解析可静态看到的局部/字段/参数类型接收者（含注解/限定字段与 `this.field.method()`）。
- C 单文件内多单元跨章分章、0 字节文件包占位行与私有类型正文单列属于通用章节规划/呈现层限制；适配器只提供文件、单元与可见性事实，宏展开与预处理分支不解析。
- Python 同名包后缀不猜测归属，条件导入不区分运行期可选依赖。

## 验证记录

- 聚焦单测（在 `bookwright/` 目录执行）：`.venv/bin/python -m pytest -q src/test/test_languages.py src/test/test_language_inventory_golden.py src/test/test_language_syntax.py src/test/test_language_base_extra.py` → `188 passed, 223 subtests passed`。
- 真实语料基准：适配器边界修复后尚未重跑；重跑入口 `src/python/core/book_benchmark.py`（确定性模式，无付费 LLM），真实源树路径见 `data/tmp/bench-corpora/provenance.json`、`data/tmp/c`、`data/tmp/rust`。

## 动作

按语言适配器逐项补调用边、声明解析、包/模块归属、可见性与边界测试，更新黄金夹具并复跑真实语料基准记录双次读数；保持语言无关公共模型。

## 验收

各语言真实语料基准覆盖率/门禁/质量稳定并记录双次读数，适配器边界测试与 golden 更新；已知缺口清单逐项关闭或记录为明确产品限制。

## 事实位

`docs/plan/adapter-boundaries/`。
