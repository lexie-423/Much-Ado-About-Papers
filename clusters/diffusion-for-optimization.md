# Diffusion for Optimization
### 从生成不确定性，到生成可行解

[← Paper Trail](README.md) · [话题 × 方法](../METHODS.md) · [💬 讨论 #1](https://github.com/lexie-423/Much-Ado-About-Papers/issues/1)

## 文献列表

| 编号 | 文献 | 年份 | 期刊 / 会议 | PDF | 附录 | 定位 |
| --- | --- | --- | --- | --- | --- | --- |
| P0 | [Diffusion-DFL: Decision-focused Diffusion Models for Stochastic Optimization](https://arxiv.org/abs/2510.11590v1) | 2025 | arXiv 预印本 | [📄 PDF](../papers/general-or-methodology/2025-Zhao-Diffusion-DFL-Stochastic-Optimization.pdf) | [正文内，PDF p.16 起](../papers/general-or-methodology/2025-Zhao-Diffusion-DFL-Stochastic-Optimization.pdf#page=16) | 扩散模型学习不确定参数的条件分布，以决策目标训练 |
| P1 | [NExCO: Native Solution Expansion for Diffusion-based Combinatorial Optimization](../papers/general-or-methodology/2026-Wang-NExCO-Native-Solution-Expansion.pdf) | 2026 | ICLR 2026 | [📄 PDF](../papers/general-or-methodology/2026-Wang-NExCO-Native-Solution-Expansion.pdf) | [正文内，PDF p.15 起](../papers/general-or-methodology/2026-Wang-NExCO-Native-Solution-Expansion.pdf#page=15) | 同样使用 diffusion，生成对象转为组合优化解 |

P0：Zihao Zhao、Christopher Yeh、Lingkai Kong、Kai Wang。  
P1：Yu Wang、Yang Li、Jiale Ma、Junchi Yan、Yi Chang。

## 对比

| 比较维度 | P0 · Diffusion-DFL | P1 · NExCO |
| --- | --- | --- |
| 生成什么 | 给定上下文的不确定参数样本 | 图上组合优化问题的决策变量 / 部分解 |
| 优化如何参与 | 用生成样本求解随机优化，并以决策目标训练预测分布 | 将自适应解扩展融入 masked diffusion 的解码过程 |
| 关键方法 | 重参数化；基于 score function 的梯度估计 | Time-agnostic GNN；置信度候选集；可行性投影 |
| 约束在哪里处理 | 由下游优化问题的约束定义可行决策 | 在逐步扩展解的过程中，用问题特定投影维护可行性 |
| 训练关注点 | 下游决策质量，而非仅降低预测误差 | 从受掩码扰动的部分状态恢复目标解 |
| 论文中的任务 | 合成生产决策、电力调度、投资组合优化 | TSP、MIS、CVRP |
| 分类 | 通用优化方法 × 机器学习与 AI / 优化与算法 | 通用优化方法 × 机器学习与 AI / 优化与算法 |

## 讨论问题

1. **生成参数还是生成解？** 对具体 OM 问题，什么时候应保留显式优化器，什么时候适合训练生成式求解器？
2. **能否组合两条路线？** 例如由 P0 生成需求情景，再用 P1 式求解器处理路径决策。
3. **如何处理硬约束？** 迁移到医疗排班的时间窗、技能匹配、同步服务与连续照护时，可行性投影应如何设计？
4. **怎样公平评价？** 在控制训练数据和计算预算的前提下比较可行率、决策成本、推理时间与分布外表现。
