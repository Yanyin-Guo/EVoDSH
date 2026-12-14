<div align="center">

# EVoDSH

### 面向智能体工作流的递归自改进框架

**A recursive self-improvement harness for agent workflows.**

[介绍视频](media/gyy-evodsh-rsi.mp4) · [实验记录](docs/experiments.md) · [系统架构](docs/architecture.md) · [快速开始](#快速开始)

</div>

![EVoDSH 的 RSI 工作流改进](media/rsi-effect.gif)

EVoDSH 是构建在 DeepSeek Harness（DSH）之上的递归自改进（Recursive Self-Improvement, RSI）框架，将智能体的运行轨迹转化为可验证、可继承的工作流策略。框架把任务执行、轨迹诊断、策略提议与配对评估闭环衔接，在保持底层模型权重不变的前提下，持续演化围绕模型运行的执行系统。

## RSI 核心优势

- **提升任务成功率与执行稳定性**：将历史执行中的失败模式与有效做法沉淀为结构化工作流策略（如前置诊断、上下文聚焦与证据校验），在模型介入前补齐关键约束与状态信息，减少因上下文缺失、工具误用或盲目试错引发的任务失败。
- **显著降低 Token 消耗与模型往返**：识别执行轨迹中重复出现的确定性步骤，将其前移为工作流预执行操作，同时按失败边界裁剪无关上下文，消除冗余探索。在两项留出服务修复任务的配对实测中，模型调用减少 **22.2%**，总 Token 消耗降低 **22.4%**，最终检查保持 **100%** 通过。
- **零微调、可继承的策略演化**：无需重新训练或微调底层模型，每轮通过评估的局部策略自动进入版本谱系并成为下一轮演化的父节点，支持跨模块组合叠加与拒绝历史复用。
- **全链路证据归因与可复核门控**：每轮策略提议、配置差异、工具观察与 API 用量均通过内容哈希关联，配合配对评估与回归门控，确保工作流改进可量化、可追溯、可回滚。

## 核心思路

EVoDSH 采用内外双层闭环架构。内层在原生 DSH 运行时中调用模型与工具，完成具体任务并产出可核查的执行轨迹；外层控制面读取历史轨迹，针对目标模块提出局部策略修改，在相同任务集上与父策略进行成对评估，再将有效策略继承为下一轮演化的起点。

[![EVoDSH 方法框图](media/evodsh-method.png)](media/evodsh-method.png)

通过这种双层递归机制，Harness 从静态的编排脚本演进为能够随执行经验不断优化的自适应系统。

## 创新点与系统特色

| 核心特性 | 技术机制 | 研究与工程价值 |
| --- | --- | --- |
| 轨迹驱动的诊断式提议 | 将工具观察、模型调用链与完整任务 Token 开销组织为结构化证据 | 从实际执行瓶颈自动定位可优化步骤，替代人工经验调优 |
| 策略谱系与递归继承 | 围绕预执行、上下文作用域等解耦模块开展局部配置搜索 | 保留并叠加多轮有效修改，利用拒绝历史避免重复探索 |
| 正确性与开销联合门控 | 同任务配对比较任务通过率、模型调用次数与全量 Token 消耗 | 同时保障修复正确性与推理效率，防止以牺牲质量换取压缩 |
| 原生可视化审计界面 | 将策略迭代、模型提议、工具轨迹、代码补丁与用量账本融入 DSH | 直接复核每一轮 RSI 决策依据，支持模块消融与贡献归因 |
| 解耦的模块化扩展接口 | 分离运行时插件、任务域适配器、提议器与独立评估器 | 平滑扩展至新模型、新工具链及外部评测基准（支持 RRSI / Harbor） |

## 案例实测：两轮递归改进

以 Python 服务修复任务为例，外层提议器分析开发阶段（路由拼接与 TTL 边界任务）的执行轨迹后，连续提出并验证了两轮工作流改进：

1. **预执行诊断与读取**：将重复出现的确定性检查与源码读取前移至模型调用之前。
2. **失败模块上下文聚焦**：继承第一轮预执行策略，进一步按失败边界裁剪进入模型的源码上下文。

随后在两项留出测试任务（标签去重与重试退避）上进行配对评测：

| 指标（两项留出任务合计） | 基础工作流 | EVoDSH 演化工作流 | 变化 |
| --- | ---: | ---: | ---: |
| 最终检查通过 | 10 / 10 | 10 / 10 | 持平 |
| 模型调用次数 | 9 | 7 | −22.2% |
| 总 Token（含缓存输入与输出） | 35,044 | 27,210 | −22.4% |
| 工具操作次数 | 7 | 8 | +1 |

在保持 100% 检查通过率的同时，总 Token 消耗降低 **22.4%**，模型调用次数减少 **22.2%**。

[观看中文介绍视频](media/gyy-evodsh-rsi.mp4) · [打开本地播放器](media/index.html)

## 实验结果汇总

在 100 项服务修复任务（每项含 2 个公开检查与 3 个独立最终检查，合计 500 个检查项）上的配对评估汇总如下：

| 指标 | 基础工作流 | EVoDSH | 变化 |
| --- | ---: | ---: | ---: |
| 任务数 | 100 | 100 | — |
| 修复通过率 | 89% | 98% | +9% |
| 检查项通过 | 454 / 500 | 492 / 500 | +38 项 |
| 模型调用 | 439 | 340 | −22.6% |
| 总 Token | 1,685,705 | 1,316,627 | −21.9% |
| 执行耗时 | 1,246.2 s | 1,055.0 s | −15.3% |
| 工具操作 | 324 | 400 | +76 |

任务修复通过率提高，并且 EVoDSH 将模型调用由 439 次降至 340 次（**−22.6%**），总 Token 降低 **21.9%**，总耗时缩短 **15.3%**。前置确定性检查与失败边界上下文聚焦将重复探索转化为低开销工具步骤，显著压缩了模型往返与输入冗余。

## 原生 Harness 集成

EVoDSH 完整兼容 DSH 的会话与工具生态，并将 RSI 控制与审计流程直接接入同一界面：

- **模型与接口**：支持原生 Provider 配置、OpenAI 兼容接口及多模型切换。
- **上下文与统计**：提供 Trajectory 轨迹追踪、Statistics 用量统计、上下文压缩与预算账本。
- **Skills 与 MCP**：支持技能自动发现、标准 MCP 工具服务与证据查询。
- **RSI 审计面板**：集中查看策略迭代、模型提议、前后轨迹对比、代码补丁与消融归因。

已有 DSH 环境的用户可以单独安装 RSI 插件，在自己的 profile 内记录证据、配对评估前置上下文策略，并显式启用通过检查的策略。见 [RSI 插件安装与演示](docs/rsi-profile.md)。

## 快速开始

环境要求：Python 3.12、Node `^24.22.3 || >=26.13.1`、pnpm `11.28.5`。

```bash
git clone https://github.com/Yanyin-Guo/EVoDSH.git
cd EVoDSH
python3.12 -m venv .venv
source scripts/activate.sh
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps -e .
pnpm install --frozen-lockfile --ignore-scripts
pnpm build
pnpm build:evolution-ui
pnpm setup:web
python scripts/import_showcase.py
pnpm web:evodsh
```

打开终端输出的本地链接并进入 **RSI 服务修复** 面板，即可离线浏览随仓库附带的实测轨迹与策略演化记录。后续启动只需执行 `source scripts/activate.sh` 与 `pnpm web:evodsh`，详细配置见 [使用手册](docs/usage.md)。

## 运行自己的 RSI 实验

```bash
python scripts/run_research.py --max-usd 0.03 --max-requests 80
```

在终端提示中输入 DeepSeek API key 后，输入 `evolve` 启动演化流程，`status` 查看累计用量，`quit` 退出。运行记录保存在 `.evodsh/coding-study`，预算参数控制 API 额度上限。

## 代码结构

```text
src/evodsh/        RSI 控制面、任务域、配对评估与证据存储
packages/          DSH 插件、轨迹记录、上下文装配与原生界面
scripts/           实验运行、结果校验、本地启动与演示制作
examples/results/  可导入的实测报告与逐次 API 用量收据
profiles/          模型、工具与原生运行配置
plugins/           可演化工作流组件
docker/            隔离执行环境配置
tests/             控制面、评估一致性与原生集成测试
```

[方法与相关工作](docs/research.md) · [系统架构](docs/architecture.md) · [扩展接口](docs/extensions.md) · [技术设计](docs/technical-design.md)

## 参考与致谢

EVoDSH 构建在 [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) 之上，设计中吸收并参考了 [HarnessMM](https://github.com/YuhuaJiang2002/HarnessMM)、[Harness²](https://github.com/google-research/harness2)、[RRSI](https://github.com/google-research/rrsi)、[Meta-Harness](https://github.com/stanford-iris-lab/meta-harness) 与 [PluginRSI](https://github.com/syr-cn/PluginRSI) 的核心思想。方法联系见 [方法文档](docs/research.md)，上游提交与文件指纹见 [来源锁文件](upstream.lock.yaml)。

项目作者：**Gyy** · [Yanyin-Guo](https://github.com/Yanyin-Guo)。代码采用 Apache-2.0 协议发布，依赖与图形资产署名见 [第三方说明](THIRD_PARTY_NOTICES.md)。
