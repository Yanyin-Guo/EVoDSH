# 源码与方法来源

所有上游参考仓库的提交哈希、查阅路径与文件指纹统一记录于 [upstream.lock.yaml](../upstream.lock.yaml)。

| 参考来源 | 设计联系 | 对应模块 |
| --- | --- | --- |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | 原生运行时、会话模型、SDK、上下文与界面插槽 | `packages/`、`profiles/` |
| [HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM) | 确定性决策复用与完整任务开销核算 | 工作流预执行、用量账本 |
| [Harness²](https://github.com/google-research/harness2) | 递归候选提议、成对比较与策略继承 | RSI 提议与评估流程 |
| [RRSI](https://github.com/google-research/rrsi) | 标准任务域、约束式局部改进与历史反馈 | `evolution/rrsi_adapter.py` |
| [Meta-Harness](https://github.com/stanford-iris-lab/meta-harness) | 历史轨迹检索与评估证据查询 | 证据存储、原生审计界面与 MCP |
| [PluginRSI](https://github.com/syr-cn/PluginRSI) | 单模块策略变异、组件复用与贡献归因 | 模块候选与消融归因 |
| [dsh-self-evolving](https://github.com/timwhitez/dsh-self-evolving) | Loader 准入生命周期与执行隔离 | `execution/`、`scripts/loader-probe.mjs` |
| [Harbor](https://github.com/harbor-framework/harbor) | 外部 Agent 协议与独立评分适配 | `evaluation/harbor_*` |
| [Deep Agents](https://github.com/langchain-ai/deepagents) | 大型输出外部化与按需读取 | `store.py`、`memory.py` |
| [OpenHands SDK](https://github.com/OpenHands/software-agent-sdk) | 工作区状态与执行环境分离 | `execution/workspace.py` |

原生界面通过精确查询路由、`rpc.call` 与官方 ModuleLoader 契约集成；API 费用依据 [DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/) 与逐请求用量核算。完整依赖许可与图形署名见 [第三方说明](../THIRD_PARTY_NOTICES.md)。
