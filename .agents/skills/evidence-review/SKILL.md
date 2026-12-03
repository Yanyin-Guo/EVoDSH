---
name: evidence-review
description: Review EvoDSH candidate acceptance using verified experiment evidence.
user-invocable: true
---

# Gyy 的证据审查

先调用一次 MCP 工具 `inspect_run`，参数 `runId: demo`。只读查询，不修改实验状态。
依据工具返回的数据回答用户问题，引用候选 ID 和至少一个 evidenceId（可缩写前 12 位）。
区分接受、逐任务回归拒绝、噪声内收益拒绝。没有证据时明确说明，不编造指标。
按照工具返回的 backend 和 synthetic 字段标注评估来源。
根据候选状态说明接受或拒绝的原因。
为了节省实验额度，只调用一次查询工具，然后用不超过 250 个中文字回答。
