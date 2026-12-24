# 配置登记表

> 软件：bookwright — 源码分析成书工具 v0.10-dev
> 版本：v0.10-dev
> 定位：**配置键的唯一登记处与三条判据**——哪个键属于哪个文件、谁读它、哪些键可以自由命名。
> 键的取值含义见 `../manuals/how-to-config.md`；本文件只管「有没有这个键、谁在用」。

## 1. 三条判据（`config_schema.py`）

| 判据 | 含义 | 失败示例 |
| --- | --- | --- |
| `UNREGISTERED` | 配置文件里出现登记表不认识的键 | 拼错的 `font_stack_san`；删掉代码后留下的 `[sources].language` |
| `READERLESS` | 登记表里某行的读者为空 | 加了登记但没写谁读它 |
| `DUPLICATE` | 同一个键在两个配置文件里各声明一次 | `src_main` 同时出现在 `book.toml` 与 `base.json` |

登记表本身是数据：`src/python/lib/_defaults/config-schema.json`。加一个键＝在同一个 diff 里
加一行登记（键路径 → 读者文件），代码与登记一起评审。

## 2. 哪些文件进判据

| 文件 | 归谁 | 说明 |
| --- | --- | --- |
| `book.toml` | 书的身份与结构 | 章节清单、编号、覆盖、书名/作者、`[cover]` 行名、`[chapters.blurbs]`、`[chapters] ladder`（四层阅读阶梯的层名，空=该判据不适用） |
| `base.json` | 工具链基础设施 | 路径、`[sources]` 分析口径、基线位置、`[toolchain]` 预算 |
| `style.json` | 写作规则与阈值 | 图注词表、质量/文风阈值、`[limits]` 文件预算 |
| `llm_settings.json` | LLM 运行参数 | 每日额度、受控运行预算（`budget`）、温度、超时 |
| `llm_provider.json` | provider 路由 | 默认 provider、场景 → provider/强度 |

`data/language/*.json`、`data/templates/templates.toml`、`llm_pricing.json`、
`glossary.toml`、`case-studies.toml` 是**数据文件**（键由内容决定），不进判据。

容器书 `books/<书标识>/` 可以在自己的 `meta/config/{base,style}.json` 与 `meta/templates/templates.toml` 保留本书的配置与模板；存在时优先于树级 `data/config` 与 `data/templates`，未保留时回退树级文件（`llm_*.json` 始终读树级配置）。

## 3. 开放表（键可以自由命名）

登记表里 `open_tables` 声明这些前缀下的键不做逐键登记，因为键名是书自己的数据：

```text
book.toml            chapters.packages / chapters.titles / chapters.numbering /
                     chapters.coverage / chapters.blurbs / chapters.generated_blocks / llm.prompts /
                     llm_tasks.default / llm_tasks.tasks
base.json            baselines / reports / sources.suffixes
style.json           captions.presets / style_rules / claims.markers /
                     prose.forbid_phrases / prose.sections / content_depth
llm_settings.json    scenarios / generation
llm_provider.json    providers / routing.scenario
```

`_note`、`_source`、`_fetched`、`_fx_note` 是说明性键，列在 `ignored`。

## 4. 阈值写在哪儿

`base.json [toolchain]` 与 `style.json` 的各表合并成 `THRESHOLDS`（后者逐键覆盖），这是**默认值**。

区间类阈值另有更近的一档：**书自己在 `book.toml` 里声明的优先**。样板是 `book_quality` 的章长判据——
区间由 `book.toml [quality] chapter_lines` 声明，工具链那条「短书」默认值只在书没声明时用，报文里会说明
用的是哪一条（`technical.md` 「通用性」一节）。

所以**不能一句话说「`book.toml` 不写阈值」**：区间这类要按书定的可以写，写了会被读；而 `book.toml` 里
出现只有 `base.json`/`style.json` 认的键才会被判成 `UNREGISTERED`。改这一节时先看 `config_schema.py`
认可的位置，别把正在生效的书级声明删掉。

登记表里 `style.json` 的生成容量键由 `ingest/design_excerpts.py` 读取：`generation.max_section_excerpts`
管每节附带的摘录数量，`generation.max_excerpt_lines` 管单段方法摘录的最大行数；两行都登记在
`lib/_defaults/config-schema.json`，键的语义与缺省值只在 `../manuals/how-to-config.md` 说明。

## 5. 怎么跑

```bash
python bookwright/src/python/audit/config_schema.py           # 逐条列出问题
python bookwright/src/python/audit/config_schema.py --json    # 机器可读
python bookwright/src/python/make.py check --only config_schema
```

## 归档
- 无（本文件随工具链版本演进，不入 `docs/archive/`）
