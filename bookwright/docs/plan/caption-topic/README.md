# 图注与图体同指

一件图上的两行字：图注说「这张图讲什么」，图体画「这张图长什么样」。两者应该指的是同一件事，
但它们是两次写成的——图注在正文里手写，图体在围栏里画——所以能各说各的而不被发现。

空模板时期这对偏差是隐形的：图体是三个空标签框，图注写什么都「不算错」。当图体重画成真正的
内容之后，读者第一次能并排比较两行字，错位就露出来了。

## 这一层的事实位

- 读数与存量：`docs/managements/review-findings.md` 的图注与图体不同指一条
- 判据：`audit/captions.py` 的 `TOPIC` 类型，阈值 `style.json` 的 `captions.topic_min_overlap`
  与 `captions.topic_margin`，存量在 `books/<书标识>/baselines/captions.json`
- 生成侧：`manuscript/figures.py --derive-caption` 与作图环节的同源输出
- 动作与验收：同目录的 `plan.md`

## 判断口径

一张图的图注与它自己的图体，词语重合比例不得低于 `topic_min_overlap`；同时不得出现「与相邻一张
图体的重合高出 `topic_margin` 以上」——那正是图注写给邻图的签名。两条都成立才判 `TOPIC`。

为什么用词语重合而不是语义：门禁要能一次跑完全书、结果可复现、不依赖模型。粗也就粗在这里，
所以存量进基线只减不增，新增的由人复核一次。
