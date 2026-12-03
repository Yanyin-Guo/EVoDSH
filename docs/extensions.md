# 扩展接口

EVoDSH 将运行时插件、任务域、演化策略与可视化界面解耦为标准扩展点，支持按需接入新任务、新模型与外部评测框架。

| 扩展维度 | 入口位置 | 扩展内容 |
| --- | --- | --- |
| 服务修复任务 | `src/evodsh/evaluation/coding.py` | 任务契约、公开检查、独立最终检查及数据集划分 |
| 工作流策略 | `src/evodsh/evaluation/coding.py` 中的 `POLICIES` 与 `preflight` | 可演化策略字段、前置工具逻辑、工具预算与回归门控 |
| 策略提议器 | `scripts/run_coding_study.py::propose` | 提议提示模板、候选合法性校验、历史反馈注入与成本统计 |
| 通用离线任务域 | `src/evodsh/evolution/rrsi_adapter.py` | 基于 RRSI Domain 接口接入自定义任务集与评分器 |
| 完整仓库级评测 | `src/evodsh/evaluation/harbor_*`、`scripts/harbor-worker.mjs`、`docker/` | 可复现工作区、测试命令、超时策略与容器隔离环境 |
| 原生运行时插件 | `packages/*` | Cordis 服务注入、Schema 配置与生命周期钩子 |
| 原生 UI 面板 | `packages/evolution-ui/src/client` | DSH 插槽注册、认证查询路由与证据审计视图 |
| 模型与计费网关 | 原生 Provider / `scripts/live_gateway.py` | 模型端点、白名单、用量解析、价格表与预算预留 |
