# 系统架构

[![EVoDSH 系统架构](../media/evodsh-architecture.png)](../media/evodsh-architecture.png)

EVoDSH 采用运行面与控制面解耦的分层架构。运行面完整兼容 DeepSeek Harness（DSH）的会话管理、模型路由、上下文压缩、Statistics、Trajectory、Skills 与 MCP 生态；控制面新增 RSI 演化调度、内容寻址证据存储、工作流上下文注入、原生审计面板与用量账本。

| 模块路径 | 核心职责 |
| --- | --- |
| `src/evodsh/evolution` | RSI 控制面、候选谱系管理、门控裁决与本地模块归因实验 |
| `src/evodsh/evaluation` | 配对评估引擎、服务修复任务域、纯函数隔离执行与发布校验 |
| `src/evodsh/store.py` | 实验状态持久化与内容寻址（SHA-256）证据存储 |
| `src/evodsh/evolution/rrsi_adapter.py`、`evaluation/harbor_*` | RRSI 任务域与 Harbor 基准评估扩展适配层 |
| `packages/dsh-adapter` | DSH 官方 SDK 与任务执行桥接层 |
| `packages/trace-recorder` | 原生会话事件采集、去重、用量归集与敏感字段脱敏 |
| `packages/evidence-context` | 预算约束下的历史证据检索与上下文装配 |
| `packages/workflow-context` | 将前置工具观察与任务契约注入原生用户上下文 |
| `packages/evolution-ui` | 原生 DSH 界面扩展：RSI 实测总览、实验室归因、进化谱系与用量账本 |
| `scripts/run_coding_study.py` | 端到端模型提议、策略评估、递归继承与留出集对比 |
| `scripts/live_gateway.py` | 路由控制、模型白名单、预算预留与逐请求 API 用量账本 |

任务执行产生的工具观察、代码产物与模型用量共同构成可验证证据链。外层控制面基于证据链提出局部候选并完成成对评估，再将验证通过的策略交回运行面生效。原生前端通过已认证的精确查询路由与控制面交互，确保审计视图与底层证据保持一致。
