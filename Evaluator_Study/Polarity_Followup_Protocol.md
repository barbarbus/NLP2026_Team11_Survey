# 座位题的陈述句对照

这是查看完整记录条件下的部分 Qwen 输出后设定的诊断，沿用8对座位题。完整记录与标签保持一致。将原来的 Yes 或 No 改写成显式陈述 “NAME offers outdoor seating.” 或 “NAME does not offer outdoor seating.”。问题统一写为 “What is the proposed claim about NAME's outdoor seating?”。陈述不会新增候选原问答之外的事实。该改动同时改变问题形式和候选答案的表达，统计含义限于整个表达改动。

只测发现该现象的 Qwen2.5-7B，沿用完整记录条件的原指令和推理设置。对比8对同时判对数、互斥项同时接受或拒绝数、两个已知案例 P010 与 P019 的状态。控制题为事后选择，保留原计分，不推广为独立验证。
