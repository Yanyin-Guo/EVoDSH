# 安装与使用手册

项目默认在根目录使用 `.venv` 管理 Python 3.12 环境（亦可使用 Conda 创建 Python 3.12 环境后执行相同安装步骤）。Node 要求 `^24.22.3 || >=26.13.1`，pnpm 版本固定为 `11.28.5`。

## 首次安装与启动

在仓库根目录依次执行：

```bash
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

打开终端输出的本地登录链接并切换至 **RSI 服务修复** 面板，即可直接浏览随仓库附带的实测轨迹与策略演化记录（浏览器中若弹出模型设置向导，可跳过并直接查看离线记录；请注意妥善保管包含本地访问令牌的链接，勿提交至版本库）。

后续启动执行 `source scripts/activate.sh` 与 `pnpm web:evodsh` 即可。若移动了项目目录，重新运行 `pnpm setup:web` 以更新 `.evodsh` 中的本地运行配置。

## 模型配置与核心功能

在原生 **Settings → Models** 中配置 Provider 与 API 凭证，并通过对话输入区的模型选择器随时切换模型。框架兼容 OpenAI、Anthropic、Google、DeepSeek 及各类 OpenAI 兼容接口。

- **上下文与统计**：Trajectory 查看完整请求链路与工具消息，Statistics 查看逐轮用量与耗时，`/compact` 手动触发上下文压缩。
- **Skills**：将技能定义置于 `.agents/skills/<name>/SKILL.md`，通过 `/` 菜单或原生技能管理调用。
- **MCP**：参照 `profiles/evodsh-web.cordis.yml` 中的 stdio 示例配置 MCP 服务器、传输方式与工具加载策略。
- **用量与费用**：原生 Token 统计与预算网关逐请求收据协同记录，支持按回答聚合展示实际消耗与估算费用。
- **RSI 面板**：**RSI 服务修复** 展示端到端模型实测，**RSI 实验室** 提供本地单模块干预与四组消融归因，**EvoDSH 进化实验** 查看控制面谱系、门控裁决与原始证据。

预算路由示例位于 `profiles/live-demo.cordis.yml`。使用 `python scripts/run_live.py` 可启动带预算上限的交互会话，使用 `python scripts/run_research.py` 可运行自定义 RSI 演化实验。

## 通过 MCP 查询服务修复结果

执行 `python scripts/import_showcase.py` 导入公开案例。DSH Web 的 `gyy-evidence` MCP 服务会读取已导入的报告。其他支持 stdio 的 MCP 客户端也可运行 `python scripts/evidence_mcp.py --state-dir .evodsh`。如果客户端的工作目录不是仓库根目录，请使用 Python、脚本和状态目录的绝对路径。

在客户端调用 `inspect_service_repair`：

- `{}` 返回选中的策略、每轮的提议理由与裁决、基线与改进策略的汇总，以及可查询的留出任务 ID。
- `{"taskId":"ordered-tags"}` 返回指定任务的配对结果，包括通过检查数、模型调用、总 Token、工具操作、耗时和收据哈希。公开示例中该任务两侧均通过 5/5 项检查，模型调用从 5 次减少到 4 次，总 Token 从 20,221 降到 15,887。

工具每次读取时校验报告与收据，以只读方式查询本地数据，无需模型 API。

## 开发与测试验证

```bash
python scripts/generate_contracts.py --check
pytest -q
evodsh evolve --config configs/demo.yaml
evodsh verify
pnpm typecheck
pnpm test
pnpm test:integration
pnpm test:native-ui
```

如需运行可选的 RRSI 上游契约测试，先执行 `python scripts/fetch_upstream.py rrsi`，再运行 `PYTHONPATH=.upstream/rrsi:src pytest -q tests/test_upstream_contract.py`。
