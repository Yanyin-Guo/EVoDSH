---
name: rsi-lab-review
description: Audit EvoDSH RSI lab recursion, evidence, independent validation and measured module attribution.
user-invocable: true
---

# Gyy 的 RSI 实验审查

用户给出实验 ID 后，用只读 MCP `inspect_lab({runId})` 读取报告。
检查父子关系、每次修改的单一策略字段、接受和拒绝的门控理由，以及拒绝历史复用。
解释四组消融中单模块收益与交互项。
确认最终 test 只在搜索冻结后执行。没有测试集基线时，不得计算或暗示测试增益。
引用候选 ID 和 reportSha256。
按报告中的执行器、数据来源与任务配置说明结果。
