"""The prompt a drafting task uses: the book's, else its language's, else built in.

A prompt is language and voice, so it is not the toolchain's to decide. Resolution has one
order — `book.toml [llm.prompts]`, then the language pack's `prompts`, then an English
default — and this module exists so the ingest code stays about chapters rather than about
where configuration comes from.
"""

# Last resort when neither the book nor its language pack states a prompt. It is English on
# purpose: a book that wants another language says so, instead of inheriting one silently.
FALLBACKS = {
    "lead": (
        "Write two sentences as the chapter lead: the chapter covers {pkgs} packages and "
        '{lines} lines of implementation, its title is "{title}". Do not restate the title '
        "or open with a generic template sentence. Output prose only — no lists, headings "
        "or code."
    ),
    "summary": (
        'Write two sentences as the chapter summary for "{chapter}": the chapter covers '
        "{pkgs} packages and {lines} lines; the largest package is {top}; its core units "
        "are {units}. Name no type or unit from another chapter. Do not repeat sentences "
        "from the lead or adjacent sections. Output prose only — no lists, headings or code."
    ),
    "section": (
        "Write one Chinese paragraph as the source walkthrough for `{cls}` in chapter "
        '"{chapter}" (package {pkg}, {lines} lines, {methods} public methods). '
        "Use only the given complete excerpt and facts: every mechanism, type or method "
        "you name must appear in the excerpt or facts, and never describe the excerpt itself "
        "or what it does or does not show — state only the reader-facing intent and facts. "
        "Cite at least one of {symbols} / {anchors} "
        "verbatim; invent no numbers, headings, lists or code fences. Do not repeat facts or "
        "sentences already given in adjacent sections, and avoid generic template lines.\n\n"
        "Excerpt:\n<<<\n{excerpt}\n>>>\n"
    ),
    "mechanism": (
        'Write one Chinese, self-contained mechanism narrative for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines) as continuous prose. Rewrite the mechanism, process "
        "and trade-offs from the facts below instead of listing template steps. Cover the "
        "state assignments with their complete right-hand sides, the complete conditions and "
        "branches, failure paths and recovery/cleanup calls, the persistence/verification/"
        "cleanup order, and declaration coordinates. Counts: {counts}. Declarations: "
        "{declarations}. State changes: {state_changes}. Conditions and branches: {branches}. "
        "Failure/recovery: {failure_recovery}. Persistence order: {persistence_order}. "
        "Directed cross-unit evidence: {inbound}. Paths: {paths}. Invariants: {invariants}; "
        "failures: {failures}; source excerpts: {excerpts}. Cite at least one of {symbols} / "
        "{anchors} verbatim; every mechanism, type or method must appear in the facts or "
        "excerpts, and behaviours not shown by the evidence must not be inferred. Make no "
        "cleanup, close or failure-rollback claim unless the evidence proves it; invent no "
        "numbers, headings, lists or code fences and never truncate a quote. Do not use "
        "placeholders such as '详见第X章' or '详见术语表', and do not repeat sentences or "
        "facts already stated in adjacent sections; prefer concrete symbols over boilerplate. "
        "Every required fact token below must appear verbatim (or as the same qualified "
        "symbol): {required_facts}."
    ),
    "architecture": (
        'Write one Chinese architecture-and-design synthesis for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines). Explain the roles and collaboration of the "
        "components, the classic design choices and trade-offs, and the main risks. "
        "Facts: roles={roles}; units={units}; paths={paths} (including mechanism dossiers); "
        "invariants={invariants}; failures={failures}; counts={counts}; "
        "state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. "
        "Walk through every mechanism dossier's call chain, sinks and state changes shown by "
        "the excerpts instead of only naming it; when failures is empty, make no cleanup, "
        "close or failure-rollback claim; otherwise claim every branch cleans up or closes "
        "only when the evidence proves every branch, and name only the step the evidence "
        "actually shows. "
        "Cite at least one of {symbols} / {anchors} verbatim; every mechanism, type or "
        "method must appear in the facts or source excerpts, and behaviours not shown in the "
        "excerpts must not be inferred. Standard-library imports are external, not project "
        "coupling. Invent no numbers, headings, lists or code fences. Do not repeat sentences "
        "or facts already stated in the chapter lead, summary or adjacent sections; never "
        "truncate a quote and never use '详见第X章' or '详见术语表' placeholders; prefer "
        "concrete symbols over boilerplate. Every required fact token below must appear "
        "verbatim (or as the same qualified symbol): {required_facts}."
    ),
    "flows": (
        'Write one Chinese section on key flows and collaboration for chapter "{chapter}" '
        "({pkgs} packages, {lines} lines). Follow the representative call paths and show "
        "how components collaborate, where invariants and failures sit, and how dependencies "
        "shape the flow. Dependencies: {dependencies}. Facts: roles={roles}; units={units}; "
        "paths={paths} (including mechanism dossiers); invariants={invariants}; failures={failures}; "
        "counts={counts}; state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. Explain "
        "each mechanism dossier's call chain, sinks and "
        "state changes shown by the excerpts instead of only naming it; when failures is "
        "empty, make no cleanup, close or failure-rollback claim; otherwise claim every "
        "branch cleans up or closes only when the evidence proves every branch, and name "
        "only the step the evidence actually shows. "
        "Cite at least one of {symbols} / {anchors} verbatim and "
        "invent no numbers, headings, lists or code fences. Do not repeat sentences or facts "
        "already stated in adjacent sections; never truncate a quote and never use "
        "'详见第X章' or '详见术语表' placeholders; prefer concrete symbols over boilerplate. "
        "Every required fact token below must appear verbatim (or as the same qualified "
        "symbol): {required_facts}."
    ),
    "tradeoffs": (
        "Write one Chinese section on classic design choices and trade-offs for chapter "
        '"{chapter}" ({pkgs} packages, {lines} lines). Explain the structural choices of the '
        "central units, the dependency direction, the constraints recorded as invariants and "
        "failure modes, and what each choice costs. Dependencies: {dependencies}. Facts: "
        "roles={roles}; units={units}; paths={paths} (including mechanism dossiers); "
        "invariants={invariants}; failures={failures}; counts={counts}; "
        "state_changes={state_changes}; branches={branches}; "
        "failure_recovery={failure_recovery}; persistence_order={persistence_order}; "
        "declarations={declarations}; inbound={inbound}; source excerpts={excerpts}. Ground the "
        "trade-offs in each mechanism dossier's chain, sinks, state changes and constraints "
        "shown by the excerpts; when failures is empty, make no cleanup, close or "
        "failure-rollback claim; otherwise claim every branch cleans up or closes only "
        "when the evidence proves every branch, and name only the step the evidence "
        "actually shows. "
        "Cite at least one of {symbols} / "
        "{anchors} verbatim and invent no numbers, headings, lists or code fences. Do not "
        "repeat sentences or facts already stated in adjacent sections; never truncate a "
        "quote and never use '详见第X章' or '详见术语表' placeholders; prefer concrete "
        "symbols over boilerplate. Every required fact token below must appear verbatim "
        "(or as the same qualified symbol): {required_facts}."
    ),
    "chapter-author": (
        "你在为一本源码分析书写第{number}章《{chapter}》的完整章节稿。只使用下面给出的"
        "章节模型、证据、源码摘录与事实约束，不得编造数字、坐标、符号或外部概念；"
        "程序会另行渲染图内箱线、表格与坐标清单，并提供事实与硬约束；你负责面向读者的自然叙事、解释、取舍、问题、图标题/图注/引导句与练习文案。\n"
        "编辑风格按优秀技术图书的标准：把机制讲成有因果的阅读过程——先提出读者会问的问题或场景，再交代做法、原因、代价与边界，结束时自然引出下一节；"
        "可以用类比、对比和反事实说明设计取舍，但必须落到给定事实与坐标；第一次出现的关键概念用一句自然语言解释；"
        "图表出现时只说明它回答了什么问题、新增了什么结论，不逐行报图内箱线；避免“本章口径：”“本章主责”“读图时先看…再看”等元话语、指令句和目录式列举；"
        "每段不超过一个核心观点，少用“第一、第二、第三”的编号清单，多用承接句和因果连接；不要通篇以“本章”开头。\n\n"
        "章节模型：\n{model}\n\n"
        "可选主机制候选与机制档案：\n{mechanisms}\n\n"
        "源码证据：\n{evidence}\n\n"
        "公开接口：\n{api_surface}\n\n"
        "字段清单：\n{fields}\n\n"
        "源码摘录（判断调用顺序、条件分支与状态变化时以这里展示的完整方法体为准；"
        "机制摘要若与完整源码冲突，以完整源码为准）：\n{source_excerpts}\n\n"
        "结构化机制事实（主干步骤、状态写入、条件/失败分支与恢复调用；报告主机制时应逐项核对并覆盖）：\n{mechanism_truth}\n\n"
        "必须解释的机制入口与核心方法：\n{demand}\n\n"
        "约束：\n{constraints}\n\n"
        "可用坐标：{anchors}\n"
        "可用符号：{symbols}\n"
        "可用数字：{numbers}\n\n"
        "输出要求：只输出一个 JSON 对象，不要 Markdown 代码围栏或额外说明；字段固定为 "
        "schema、chapter、guide、goals、summary、outline、main_mechanisms、paragraphs、tradeoffs、questions、figure_notes、exercises。\n"
        '1. schema 为 1；chapter 为 {{"file": "{chapter_file}", '
        '"number": {number}, "title": "{chapter}"}}。\n'
        "2. guide 为 1-2 句本章导读，用具体问题或场景吸引读者并说明读完能回答什么，避免“本章围绕……展开”模板句；"
        "导读与首节不要重复公开入口表的全量入口罗列，用一句概括并指向该表，必要时补一句建议阅读顺序；"
        "summary 为 2-3 句本章小结，只概括主线与取舍，"
        "不得复述正文已完整给出的调用序列、逐方法步骤或状态写入清单；"
        "summary 与正文遵守同一事实与断言约束，不得写“任一步出错都回滚/关闭”这类全称清理断言，"
        "主干存在 panic 出口或入口直接返回时必须区分；"
        "goals 为 3-4 条学习目标短句。\n"
        '3. outline 固定 5 条大纲对象 {{"heading": "...", "purpose": "..."}}：'
        "依次为（一）系统位置与整体机制图景，（二）核心数据模型与不变量，"
        "（三）主机制调用路径与状态变化，（四）次级机制、公开接口与失败分支，"
        "（五）源码阅读方法、关键坐标核对与待验证问题（不要把下面的设计取舍、常见误区再抄一遍）；"
        "标题可按本章内容自然措辞，但必须覆盖这五类内容，标题唯一且每个大纲标题都要有对应自然段。\n"
        "4. main_mechanisms 严格列 2-3 条主机制，每项 "
        '{{"entry": "...", "anchor": "...", "why": "..."}}；entry 与 anchor 必须取自'
        "上面的可用符号/坐标且互不重复，why 说明选择理由与后果。\n"
        "5. paragraphs 每个大纲节至少 2 段，总数 10-14 段，每项 "
        '{{"section": "大纲标题", "text": "自然段", "fact_refs": ["可用坐标或符号"]}}；'
        "text 必须是连续自然段（{paragraph_min_chars}-{paragraph_max_chars} 字），不得含标题、表格、"
        "代码围栏或列表；text 内至少原样引用两个可用坐标或符号，fact_refs 逐项列出该段依据；"
        "每段结束于句号、问号或感叹号，不得重复其他自然段或把同一事实在多节反复重述；"
        "每个自然段只聚焦一个机制、一个方法或一个阶段，多个方法必须分节或分段交代，"
        "不得把多个方法的步骤压进同一自然段；完整调用序列只在首次详细叙述的正文自然段展开一次，"
        "禁止在 summary、questions、tradeoffs、exercises 中再次完整列出；"
        "同一组失败断言、回调、字段清单或调用步骤只在一节详细讲清，其余节一句带过或说明为何相关；"
        "主方法调用的辅助方法（含递归检查）要在正文交代其与主流程的交互，辅助方法读写的状态要说明，不能只提调用名；"
        "练习和延伸思考不得首次引入正文未给出的结论；"
        "主题不同且与主线关系需要过渡的次级机制（如统计汇总与文件导出）分节或加一句过渡，不压在同一段；"
        "解释为什么这样设计、调用顺序改变会怎样、哪条失败分支保护了哪条不变量，不要写成事实清单；"
        "写作要像面向读者的技术讲解而非清单：每段先交代要解决的问题或铺垫，再解释做法与原因，最后点出边界或后果，并用一句话过渡到下一段；"
        "大纲标题应是带因果或问题感的叙事标题（如“一次提交如何跨越三个文件”），不要写成“核心类型与字段”“公开接口与源码坐标”这类目录名；"
        "句式长短错落、相邻句用因果/转折/举例自然衔接；禁止“读图时先看…再看”“先看…再打开坐标”“本章主责”“本章口径：”等指令式/模板句式，"
        "也不要连续用“第一、第二、第三”或一串短断言堆叠；字段与公开入口清单交给表格，正文只讲它与主线的关系；"
        "第一、二节可以提到系统地图、类型协作与主路径分支图的结论，但不要逐行复述图内箱线或重复图里已列的坐标。\n"
        "6. 机制方法必须出现在自然段里，并同时给出可核验的具体证据：至少包含状态变化"
        "（如“置为/写入/累加”加标识符）、条件或失败分支（如“条件 `...`/失败返回/失败分支/panic(...)”）"
        "与有序步骤（如“先…随后…/主干上/步骤 1/→”）；必须解释下面列出的全部机制入口、核心方法与同文件辅助方法（helper），"
        "缺失会被校验拒绝。\n"
        "7. tradeoffs 至少 2 条，每项 "
        '{{"constraint": "...", "choice": "...", "cost": "...", "fact_refs": [...]}}，'
        "写清约束、选择与代价，并说明反事实后果；绑定可用坐标/符号；不要与正文段落逐句重复，"
        "也不得把正文已完整给出的调用序列或逐方法步骤再列一遍；不要每条都用“问题—做法—代价—若改为”"
        "的同一句式，三条及以上不要都以“若…”反事实句收尾，至少一条给出源码级依据或量化后果。\n"
        "8. questions 至少 2 条，每项 "
        '{{"question": "...", "answer": "...", "fact_refs": [...]}}，答案必须落到可用坐标/符号与失败/条件证据，'
        "不得复述正文已完整的调用序列或逐方法步骤。\n"
        "9. 只描述源码摘录或结构化事实明确展示的行为；未展示的方法内部细节直接省略，不要写“待确认/待验证/需回看源码”；"
        "不要把同一文件里其他方法的步骤或调用（如另一个方法的刷盘判断）归到当前方法；只写该方法摘录中真实出现的调用与赋值；"
        "主线机制按源码顺序列清调用步骤、变量保存与字段更新（如高水位/计数/状态字段），不要遗漏决定分支条件的中间状态；"
        "关键状态更新的坐标旁写出具体字段名（如 tx.meta.root.root、tx.meta.freelist）；"
        "统计计数与可读性断言要交代全部写入点或拷贝边界（如元数据写入也计入计数、返回值为值拷贝）；"
        "并列的映射或状态集合要写清键、值类型与复用意图（如同一页对象被多个键共享供检查复用），不要只写“写入同一个对象”；"
        "涉及 fdatasync 时写明完整条件 NoSync 与 IgnoreNoSync（源码为 !NoSync || IgnoreNoSync），不得只写“按条件”；"
        "方法内部关键调用（如 meta.write、writeAt、io.CopyN）也要给出单点坐标，不能只给整段区间；"
        "描述落盘位置或页号选择时写明决定最终页号的赋值与条件（如 meta.write 按 txid 选择 meta0/meta1），不要把构造缓冲区时的占位页号 0 当作落盘页；"
        "源码摘录的 callees 列出的跨文件被调与坐标要在正文写出该坐标，不能停在调用方；"
        "报告错误或释放判定时写出源码中的完整消息文本（含格式化占位符），不要只给概括名；"
        "评审对事实错误零容忍。\n"
        "10. 只能引用可用坐标、可用符号和可用数字；不得出现清单之外的坐标、数字、标识符、"
        "套话、绝对排名（如“唯一/只有/最大/最高/最低”）、未证明的设计保证、跨章占位符或 Markdown 表格；"
        "正文不要写完整代码表达式或函数调用语法，只写标识符、字段名、坐标与自然语言解释。\n"
        "11. 句式以自然完整的句子为主，长短交错，平均句长控制在 25-45 字，避免连续短断言和分号流水账；"
        "公开入口数量及分配只由程序表格呈现，正文不要写“某类型贡献 N 个公开入口/合计 N 个公开入口”这类计数句；"
        "不要用一条一句的流水账罗列所有方法，不要把一段写成方法/字段的目录；"
        "围绕 2-3 条主机制组织因果叙述；每个核心方法/阶段要交代输入、状态变化、失败分支与设计后果，"
        "一次只讲一个方法或阶段，多个方法分节或分段交代，重复的观点只在一节展开；"
        "统计差值、导出快照等非主线机制要么另起一节，要么用一句过渡说明它们与提交路径的关系；"
        "公开入口表列出的每个入口都要在正文或小节交代职责与关键边界（如废弃、越界返回、关闭后行为），"
        "不得只列坐标；叙述多步动作链（如收集→清空→排序）时不要只按源码顺序串联，要补一句这样排序或清空的原因与保护的边界；"
        "常见误区每条答案必须是错误直觉加源码反证，不得复述正文已讲过的拦截、失败分支或整句重述答案。\n"
        "12. figure_notes 为 0-3 条，每项 "
        '{{"kind": "architecture|data-model|call-flow", "title": "...", "caption": "...", "lead": "..."}}；'
        "kind 对应系统架构/核心类型/主路径三张图，为你领会的图写自然标题、图注与读图引导句，"
        "不得套固定句式；title/caption/lead 只能描述生成图实际呈现的内容："
        "data-model 图只列指针/map/slice/func 或核心类型引用字段，不绘制 bool/int 等标量字段，"
        "不得声称图中包含未绘制的标量字段，也不得声称字段总数（如“十二个字段”）；"
        "architecture 图只画文件级协作方向，title/caption/lead 只描述文件级协作与模块位置，"
        "不得复述公开单元数、公开入口数或包内类型计数，也不得展开单个类型/方法的职责或调用步骤；"
        "系统地图方框行数是源码文件总行数，不等于核心类型卡片的单元实现行数；"
        "路径条数是跨文件调用路径聚合而非依赖边数，同一对文件双向路径不表示循环依赖；"
        "call-flow 图步骤行内的“实参”求值不是独立主干步骤，"
        "不计入步序，不得声称实参求值只读或无副作用，求值可能的副作用归入所属主干步骤；"
        "其条件分支区分失败分支、panic 出口与非失败条件分支，"
        "主干条件步骤（如 StrictMode 检查）仍在主干上、只是条件执行，不得写成“不进入主干”或与主干无关；"
        "不改变主干顺序的条件累加（如计时）按原地执行描述，不得写成主干跳转；"
        "panic 出口单列计数、不得算作触发 rollback/return 的失败分支；"
        "引用系统地图协作方向时按“调用方 → 被调方”核对，不得把入向来源写成出向目标；"
        "lead 需区分入口拦截、失败分支、panic 出口与非失败条件分支，必要时引用可用坐标与符号（图号由程序填入）。\n"
        "13. exercises 为 3-4 条，每项 "
        '{{"prompt": "...", "hint": "...", "review": "..."}}；'
        "写围绕具体坐标/机制的分析练习，prompt 用读者视角的问题，hint 给思路而非固定句式，"
        "review 只写指向正文小节/表/图的索引（不直接给出结论、不复述步骤、不重复正文句子），"
        "review 中不写源码坐标；"
        "不得把正文已完整的调用序列再列一遍，也不得重复同一组坐标，"
        "不要重复“先看…再核对”式固定句式。\n"
        "14. 坐标规则：方法入口引用方法声明行；语句坐标与失败返回坐标必须属于被描述的方法或语句，"
        "不得把另一方法的返回行当作当前方法的失败坐标；对方法内部阶段（取值、赋值、状态更新、清理、"
        "分块写出等）的断言必须给出该阶段语句所在行的坐标，不得只用方法入口或后一行坐标代替；"
        "主干条件/失败分支的先后以结构化机制事实与图为准：标注“位于主干第 a 步与第 b 步之间”的分支"
        "不得写成在第 b 步之后执行（如 StrictMode 检查在写脏页之后、写元页之前），"
        "“对应主干第 N 步”的分支属于该步而非其后；"
        "对边界或 nil/空值行为的断言必须给出对应检查或使用位置的坐标并说明实际行为，"
        "不得把未检查 nil 的断言写成会返回错误；"
        "同一组坐标只在一节展开，延伸思考与回顾用章节或小节交叉引用，而不是重复列出坐标。\n"
    ),
    "plan": (
        "Plan the chapters of a source-analysis book from the bounded source evidence "
        "below (package/unit summaries, public API counts, representative call paths, "
        "dependency roles, invariant/failure counts). Group by architectural narrative, "
        "not by generic file chunks: give the book an overview/architecture opening where "
        "appropriate, core component chapters, data-model chapters, key flow/algorithm "
        "chapters, and trade-off/risk chapters. Titles must be narrative Chinese names and "
        "blurbs must state the leading components and their responsibilities from the "
        "evidence; cite the evidence's names and never invent numbers or coordinates. "
        "Choose the number of chapters from the evidence size (about 4-12 for larger "
        "repositories) instead of a fixed small cap. "
        'Output a JSON array only, each item {"slug","title","blurb","packages"}; '
        "every selector (package name, or package@unit for a single-package split) must "
        "be assigned to exactly one chapter and no other selector may appear.\n\n{packages}"
    ),
    "review": (
        "You cross-review one section of a book as its reader: the scripts judge whether "
        "something is there and how big it is, you judge whether it holds together. Read "
        "only — do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Reader-side rates (measured by the scripts; lower is worse):\n{measured}\n"
        "Below their floors: {below}\n\n"
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only what a script cannot measure: an argument that jumps to its conclusion, "
        "a claim that never says how it is known, an example that does not land, a term used "
        "before it is defined, a paragraph with nothing tying it to the one before it, or a "
        "sentence or fact repeated from an adjacent paragraph or section. "
        "Script-checked properties are not your business; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "where a reader gets stuck", "evidence": "the clue in '
        'the text you judged from, with a coordinate when you have one"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
    "review_technical": (
        "You cross-review one section of a technical book for technical correctness: does "
        "every claim and citation agree with the source evidence it points at? Read only — "
        "do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only contradictions with source evidence: a symbol or coordinate that names "
        "something the quoted code does not show, a behaviour description that disagrees "
        "with the cited excerpt, a confidently stated fact carrying no checkable evidence, "
        "or a citation whose range does not contain the claim. Style, structure and reader "
        "flow belong to other lenses; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "which claim contradicts which evidence", "evidence": '
        '"the source excerpt, symbol or coordinate that proves it"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
    "review_structure": (
        "You cross-review one section of a technical book for architecture and narrative "
        "coherence: does the chapter build a sequence a reader can follow, with each part "
        "in its place? Read only — do not rewrite, do not offer replacement text.\n\n"
        'The section is "{section}" of chapter "{chapter}".\n\n'
        "Text:\n<<<\n{text}\n>>>\n\n"
        "Report only structural problems: a section that arrives before the concept it "
        "depends on, an ordering that hides the main line, a missing bridge between two "
        "parts, a detour with no link to the chapter's purpose, a repeated topic or sentence "
        "across adjacent sections, or a summary that does not answer the question the "
        "section opened. Line-level wording and unverifiable claims "
        "belong to other lenses; reporting them does not count.\n\n"
        "One JSON object per finding, these fields exactly:\n"
        '[{{"section": "section title", "quote": "text copied verbatim from the '
        'manuscript", "reason": "where the architecture or narrative breaks", "evidence": '
        '"the surrounding headings or sentences that show the break"}}]\n\n'
        "Output the JSON array only, with no prose before or after; output [] when nothing is "
        "wrong. {cut}\n"
    ),
}


def template(kind: str) -> str:
    """The template for one drafting task, before the facts are filled in.

    `_config` is imported here rather than at module level: a long-lived process (tests, the
    TUI) switches books by rebinding `lib._config`, and a module-level name would keep
    answering for the book that was active when this module first loaded.
    """
    from lib import _config  # noqa: PLC0415 - follows the active book

    prompts = _config.current().book_section("llm").get("prompts") or {}
    if isinstance(prompts.get(kind), str) and prompts[kind].strip():
        return str(prompts[kind])
    language = _config.current().language().get("prompts") or {}
    if isinstance(language.get(kind), str) and language[kind].strip():
        return str(language[kind])
    return FALLBACKS.get(kind, "")


class _KeepUnknown(dict):
    """Fill the placeholders we have; leave the rest visible instead of raising."""

    def __missing__(self, key: str) -> str:
        return "{" + key + "}"


def render(kind: str, facts: dict) -> str:
    """The prompt with the caller's facts filled in.

    A placeholder without a fact stays as written: the template is configuration, and a typo
    there should be visible in the text rather than fatal to the ingest.
    """
    try:
        prompt = template(kind).format_map(_KeepUnknown(facts))
    except (IndexError, ValueError):
        prompt = template(kind)
    required = str(facts.get("required_facts") or "").strip()
    if kind in ("mechanism", "architecture", "flows", "tradeoffs") and required:
        return f"必含事实（逐字，缺少即拒收）：{required}\n\n{prompt}"
    return prompt
