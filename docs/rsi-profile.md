# 在现有 DSH profile 中使用 EVoDSH RSI

`@evodsh/rsi-profile` 可以装到现有的 DeepSeek Harness profile。首版支持 DSH `0.2.3-alpha.3`，包含一项可评估的策略：模型开始任务前，读取指定工作区内的一份 UTF-8 观察文件，并把内容作为用户角色的上下文交给模型。插件按会话保存提示和回答的摘要、模型用量和事件证据。配对检查由 EVoDSH 的 Python 命令执行。

## 构建并安装

在 EVoDSH 仓库目录运行：

~~~bash
pnpm install --frozen-lockfile --ignore-scripts
pnpm build:rsi-profile
mkdir -p /tmp/evodsh-bundles
npm pack ./packages/rsi-profile --pack-destination /tmp/evodsh-bundles
dsh plugin --profile headless add /tmp/evodsh-bundles/evodsh-rsi-profile-0.1.0.tgz
~~~

把 `headless` 换成自己的 profile 名称即可安装到那个 profile。DSH 按原来的方式启动该 profile，并继续使用它已有的模型、授权和工具配置。安装方式遵循 [DSH bundle 指南](https://github.com/deepseek-ai/deepseek-harness/blob/841f76d3c51966375ebed9b25512ebce4ac02079/docs/user/develop/basic/publish.zh.md)。

## 无 API Key 演示

~~~bash
node scripts/demo_rsi_profile.mjs /tmp/evodsh-bundles/evodsh-rsi-profile-0.1.0.tgz
~~~

演示会在临时目录创建独立的 DSH profile、安装同一个 tarball，并启动一个只监听环回地址的模拟模型。如果默认 Python 不是你要用的解释器，可以设置 `EVODSH_PYTHON`。

示例任务是回答服务日志保留多久。基线先通过 DSH 的 `read` 工具读服务契约，再回答 `14 days`。候选把这份契约提前放进上下文，一次调用即可给出同样的答案。独立检查将两个答案分别与预期文本比较，然后用会话收据核对调用和 Token。演示还验证拒绝结果无法激活，以及启用和停用后真实的请求行为。模拟模型的用量用于验证端到端流程。

## 评估自己的任务

1. 在工作区内准备一份模型可以读取的观察文件，例如包含公开接口契约的 `service-contract.txt`。在工作区外保存配置，并把 `EVODSH_RSI_CONFIG` 设置为该配置文件的绝对路径。

   ~~~json
   {
     "workspace": "/absolute/path/to/my-service",
     "stateDirectory": "/absolute/path/to/rsi-state",
     "observationFile": "service-contract.txt"
   }
   ~~~

   插件只处理在配置的工作目录中创建的普通会话。观察文件上限为 24,000 字节，候选与激活后的策略共享同一份内容摘要。未设置 `EVODSH_RSI_CONFIG` 时 bundle 保持未启用。

2. 在目标工作区使用相同 profile、输入和模型配置各启动一次新会话。试运行模式只在本次显式启动时启用候选观察。两个会话应使用同一个工作区状态。

   ~~~bash
   export EVODSH_RSI_CONFIG=/absolute/path/to/rsi.json
   cd /absolute/path/to/my-service
   EVODSH_RSI_MODE=baseline dsh headless --json "How long are service request logs retained? Reply with only the duration."
   EVODSH_RSI_MODE=trial dsh headless --json "How long are service request logs retained? Reply with only the duration."
   ~~~

   从两次输出的 `final` 记录取各自的 `sessionId`。如果使用交互式 profile，为每个模式重启宿主并开一个新会话，保留对应的会话 ID。首版的比较器要求每个会话只有一个完整回合，并使用预先准备的独立纯文本答案进行验收。例如在工作区外保存内容为 `14 days` 的 `expected.txt`。

3. 安装 EVoDSH 的 Python 包后运行以下命令。可以重复传入 `--pair` 来比较多项任务。控制面会检查配对输入与模型设置是否一致、候选上下文是否真的进入会话、每个任务的答案和总用量。候选须通过所有答案检查，总 Token 不得增加，并有正确率、模型调用次数或 Token 收益。

   ~~~bash
   python /path/to/EVoDSH/scripts/rsi_profile.py --config "$EVODSH_RSI_CONFIG" compare \
     --pair BASELINE_SESSION TRIAL_SESSION /absolute/path/to/expected.txt
   python /path/to/EVoDSH/scripts/rsi_profile.py --config "$EVODSH_RSI_CONFIG" activate \
     --pair BASELINE_SESSION TRIAL_SESSION /absolute/path/to/expected.txt
   ~~~

   `activate` 会重新核对证据，在状态目录的 `comparisons/` 保存比较结果，并写入引用该结果的激活快照。用默认的 `active` 模式重新启动 profile，即可在该工作区的新会话中应用策略。观察文件内容改变时，原快照将停止生效。

## 停用或卸载

~~~bash
python /path/to/EVoDSH/scripts/rsi_profile.py --config "$EVODSH_RSI_CONFIG" disable
dsh plugin --profile headless remove @evodsh/rsi-profile
~~~

`disable` 清除激活快照。重启 profile 后恢复原工作流。卸载 bundle 后仍可从配置的状态目录查阅已记录的会话证据。
