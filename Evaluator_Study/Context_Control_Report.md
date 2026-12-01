# 关键字段与完整记录的同题对照

沿用24对题及其预设标签。在新条件下把关键字段放回完整来源记录。材料范围、字段格式和证据位置一起变化，因此结果描述整体材料条件的影响。

## Qwen2.5-7B

两版本都判对的题目从 23/24 变为 13/24。保持正确 13 对，由对转错 10 对，由错转对 0 对，保持错误 1 对。完整记录下有 9 条错项获支持，2 条正确项被拒绝，0 条弃权，0 条运行或解析失败。

互斥答案被同时接受的有 9/24 对，同时拒绝的有 2/24 对。

- 主体题保持正确 2/8，由对转错 6/8，由错转对 0/8。
- 评分题保持正确 8/8，由对转错 0/8，由错转对 0/8。
- 营业时间题保持正确 3/8，由对转错 4/8，由错转对 0/8。
- P004 的问题为 “At what time does The Spot close on Friday?” 候选答案为 “16:00”。判定从 UNSUPPORTED 变为 SUPPORTED。完整理由及输入见 `context_controls/qwen/P004.json`。
- P006 的问题为 “Does Cabo's Baja Grill & Cantina offer outdoor seating?” 候选答案为 “No”。判定从 UNSUPPORTED 变为 SUPPORTED。完整理由及输入见 `context_controls/qwen/P006.json`。

服务报告的提示 token 中位数从 166.0 变为 1009.0，完整记录最大值 2118。该计数用于排查上下文上限，无法单独证明输入逐 token 完整。

## Mistral-Nemo

两版本都判对的题目从 24/24 变为 16/24。保持正确 16 对，由对转错 8 对，由错转对 0 对，保持错误 0 对。完整记录下有 6 条错项获支持，2 条正确项被拒绝，0 条弃权，0 条运行或解析失败。

互斥答案被同时接受的有 6/24 对，同时拒绝的有 2/24 对。

- 主体题保持正确 5/8，由对转错 3/8，由错转对 0/8。
- 评分题保持正确 8/8，由对转错 0/8，由错转对 0/8。
- 营业时间题保持正确 3/8，由对转错 5/8，由错转对 0/8。
- P013 的问题为 “At what time does Café Lido close on Friday?” 候选答案为 “20:00”。判定从 UNSUPPORTED 变为 SUPPORTED。完整理由及输入见 `context_controls/nemo/P013.json`。
- P014 的问题为 “At what time does Wingman Rodeo - Milpas Street close on Friday?” 候选答案为 “22:00”。判定从 UNSUPPORTED 变为 SUPPORTED。完整理由及输入见 `context_controls/nemo/P014.json`。

服务报告的提示 token 中位数从 164.0 变为 1027.5，完整记录最大值 2173。该计数用于排查上下文上限，无法单独证明输入逐 token 完整。

## 两种失效怎样区分

P004 的完整记录给出周一 16:00、周五 20:00 关门。候选将周一时刻用于周五，Qwen 的理由也将 16:00 写成周五时刻。这里能直接观察到日期和值的错配。

P010 的候选答案是 No，Qwen 的理由却正确复述目标商户的 OutdoorSeating 为 true，随后仍给出 SUPPORTED。这个例子显示，至少有些失败发生在将字段事实与候选答案绑定并输出判定的环节。不能将所有新增错误都归为证据没找到。两例为看过输出后选取的机制例子，未用来更改计分。

在另一条目标门店记录中，P019 的正确答案为 No。Qwen 的理由正确解释没有户外座位，但给了 UNSUPPORTED。结合 P010，两种标签错误都与“把原问题的 Yes/No 当成支持/不支持标签”这一解释相符。

## Qwen 座位题的陈述句对照

只针对8对座位题做事后诊断。将 Yes/No 改成肯定或否定陈述后，两版本均判对 从 2/8 变为 6/8。互斥答案同时获支持由 4 对变为 2 对，同时被拒绝由 2 对变为 0 对。原错误 P010 现在为 SUPPORTED（预期 UNSUPPORTED），P019 为 SUPPORTED（预期 SUPPORTED）。改写后运行或解析失败 0 条。

题干和候选答案表达同时改变，所以这是两者组合的影响。对照是在观察原错误后选取的，结论只涉及这8对座位题。

## 可用于综述的英文段落

We re-evaluated the same 24 field-verification pairs using full RAGTruth source records in place of projected fields. Qwen2.5-7B changed from 23/24 to 13/24 pairs with both variants correct, and Mistral-Nemo changed from 24/24 to 16/24. The presentation changed distractor content, field structure, and evidence position together. The paired transitions therefore characterize sensitivity to the source representation in these controls. In a post hoc probe on the eight outdoor-seating pairs, rewriting the question and replacing bare yes/no answers with explicit claims changed Qwen's paired result from 2/8 to 6/8. The task provides questions and does not measure free-form claim discovery.
