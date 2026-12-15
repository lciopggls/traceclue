# TraceClue 仓库导航

第一次读代码，建议从 [S3Workflow.run](../backend/src/traceclue/workflows/s3.py) 开始。先看 `agent.offer` 注册了哪些工具，再看 `while agent.may_think()` 如何在模型回答和工具调用之间切换。只想运行项目，直接看[启动手册](getting-started.md)。

## 按任务找入口

| 你想做什么 | 推荐阅读顺序 |
|---|---|
| 跟踪一条聊天消息 | [聊天框](../frontend/src/components/chat-panel.tsx) → [发送逻辑](../frontend/src/hooks/use-run-actions.ts) → [HTTP 请求](../frontend/src/lib/session-api.ts) → [后端接口](../backend/src/traceclue/core/http/app.py) → [会话管理器](../backend/src/traceclue/core/execution/manager.py) → [Agent Loop](../backend/src/traceclue/workflows/s3.py) |
| 了解混合检索 | [检索设计](retrieval.md) → [检索客户端](../backend/src/traceclue/core/knowledge/client.py) → [BM25 与 RRF](../backend/src/traceclue/core/knowledge/hybrid.py) → [向量查询](../backend/src/traceclue/core/knowledge/store.py) |
| 调整自动选择规则 | [前端选项及请求字段](../frontend/src/lib/session-api.ts) → [MessageBody](../backend/src/traceclue/core/http/app.py) → [choose_strategy](../backend/src/traceclue/core/execution/manager.py) → [实际策略记录](../backend/src/traceclue/core/knowledge/client.py) |
| 新增业务查询工具 | 先核对[数据访问策略](../backend/policies/sources.toml)，再看[读数据](../backend/src/traceclue/core/data_sources/reader.py)、[工具参数和执行适配](../backend/src/traceclue/core/data_sources/tools.py)，最后在 [s3.py](../backend/src/traceclue/workflows/s3.py) 声明并注册工具。 |
| 评估检索效果 | [评测流程](evaluation.md) → [计分方式](../scripts/evaluation/metrics.py) → [开发集对照](../scripts/evaluation/compare.py) → [固定参数测试](../scripts/evaluation/holdout.py) |

## 文档与结果

| 文件 | 回答的问题 |
|---|---|
| [README.md](../README.md) | 项目解决什么问题？与上游相比有哪些变化？ |
| [docs/project-structure.md](project-structure.md) | 本页。某项功能在哪个文件中实现？ |
| [docs/getting-started.md](getting-started.md) | 如何准备数据、启动服务和排查端口问题？ |
| [docs/architecture.md](architecture.md) | 一轮排障如何串起会话、模型、工具和事件记录？ |
| [docs/retrieval.md](retrieval.md) | 用户选择、配置默认值和实际检索策略如何对应？ |
| [docs/evaluation.md](evaluation.md) | 如何运行评测、计算召回率并核对端到端测试结果？ |
| [开发集摘要](results/dev-summary.json) | 24 道题、12 组检索配置的汇总指标。 |
| [测试集摘要](results/test-summary.json) | 96 道题、3 套固定方案的汇总指标和检索延迟。 |

## 根目录与配置

| 文件或目录 | 职责 |
|---|---|
| [compose.yaml](../compose.yaml)、[infra/](../infra/) | 服务依赖、端口和挂载；前后端镜像构建及 PostgreSQL 初始化。 |
| [.env.example](../.env.example)、[.gitignore](../.gitignore) | 环境变量模板及本地产物排除规则。实际 `.env` 不提交。 |
| [backend/configs/local.toml](../backend/configs/local.toml) | 后端默认检索模式、聊天与嵌入模型配置。前端显式发送 `auto` 时走自动选择，省略策略才使用后端默认值。 |
| [backend/configs/knowledge.toml](../backend/configs/knowledge.toml) | 知识集合、发布清单与分块长度。改动切分规则后需重新构建对应知识库，已有向量不会自动更新。 |
| [backend/migrations/](../backend/migrations/)、[alembic.ini](../backend/alembic.ini) | 知识库表结构、迁移版本和 Alembic 配置。 |
| [pyproject.toml](../backend/pyproject.toml)、[uv.lock](../backend/uv.lock)、[package.json](../frontend/package.json)、[package-lock.json](../frontend/package-lock.json) | 前后端依赖声明、构建命令与版本锁定。 |
| [LICENSE](../LICENSE) | 上游 MIT 许可与版权声明。 |

## 后端源码

以下路径相对于 [backend/src/traceclue/](../backend/src/traceclue/)。同名的 `client.py` 和 `store.py` 按所在模块区分。

| 源码 | 职责 |
|---|---|
| [cli.py](../backend/src/traceclue/cli.py)、[bootstrap.py](../backend/src/traceclue/bootstrap.py)、[router.py](../backend/src/traceclue/router.py) | 加载配置、创建工作流、选择工作流阶段。`router.py` 不决定 BM25 或向量检索。 |
| [core/config/](../backend/src/traceclue/core/config/) | `settings.py` 定义配置和快照，`loader.py` 合并 TOML 与环境变量并校验。 |
| [workflows/s3.py](../backend/src/traceclue/workflows/s3.py) | 多源排障提示词、工具声明、查询去重与循环终止。 |
| [core/agent/](../backend/src/traceclue/core/agent/) | `turn.py` 管理单轮推理与工具观察，`reply.py` 解析动作和回答，`budget.py` 限制调用次数，`trace.py` 记录事件。 |
| [core/execution/](../backend/src/traceclue/core/execution/) | `manager.py` 管理提交、取消、继续及策略选择；`resources.py` 复用连接和索引；`runtime.py` 提供每轮可调用的能力。 |
| [core/tools/](../backend/src/traceclue/core/tools/)、[core/data_sources/](../backend/src/traceclue/core/data_sources/) | 前者定义工具协议与调用入口，后者根据策略读取业务记录和日志。 |
| [core/knowledge/documents.py](../backend/src/traceclue/core/knowledge/documents.py)、[store.py](../backend/src/traceclue/core/knowledge/store.py) | Markdown 分节、分块与来源定位；PostgreSQL 存取、向量排序及全文回查。 |
| [core/knowledge/tools.py](../backend/src/traceclue/core/knowledge/tools.py)、[client.py](../backend/src/traceclue/core/knowledge/client.py)、[hybrid.py](../backend/src/traceclue/core/knowledge/hybrid.py) | 分别负责模型工具参数、检索策略执行、分词与排名算法。`search_documents` 返回片段，`read_document` 按文档 ID 读回全文。 |
| [core/llm/chat/](../backend/src/traceclue/core/llm/chat/)、[core/llm/embedding/](../backend/src/traceclue/core/llm/embedding/) | 聊天模型请求与流式响应；查询向量化、模型身份和向量校验。 |
| [core/http/app.py](../backend/src/traceclue/core/http/app.py)、[core/event_log/](../backend/src/traceclue/core/event_log/)、[core/chat/](../backend/src/traceclue/core/chat/) | FastAPI 和 SSE 接口、SQLite 会话事件存储、从事件恢复会话视图与聊天上下文。 |

## 前端源码

以下路径相对于 [frontend/src/](../frontend/src/)。

| 文件 | 职责 |
|---|---|
| [main.tsx](../frontend/src/main.tsx)、[App.tsx](../frontend/src/App.tsx) | React 入口、会话导航、聊天与「查看依据」视图切换。 |
| [chat-panel.tsx](../frontend/src/components/chat-panel.tsx)、[use-run-actions.ts](../frontend/src/hooks/use-run-actions.ts)、[session-api.ts](../frontend/src/lib/session-api.ts) | 输入框和检索模式、提交与重试、HTTP 路径及请求体。 |
| [use-session-events.ts](../frontend/src/hooks/use-session-events.ts)、[state.ts](../frontend/src/state.ts) | 接收会话事件并生成消息、运行状态和实时进度。 |
| [trace.ts](../frontend/src/trace.ts)、[trace-index.ts](../frontend/src/trace-index.ts) | 将原始事件转换为可展示的步骤，按运行编号增量更新。 |
| [run-trace.tsx](../frontend/src/components/run-trace.tsx)、[trace-message.tsx](../frontend/src/components/trace-message.tsx) | 筛选运行轨迹，展开模型请求和工具输入输出。 |
| [components/ui/](../frontend/src/components/ui/)、[style.css](../frontend/src/style.css)、[vite.config.ts](../frontend/vite.config.ts) | 基础组件、全局样式与开发服务器代理。 |

## 启动与评测脚本

命令从仓库根目录运行。日常启动只需 `python scripts/start.py`，无需逐个执行下列脚本。

| 文件 | 职责 |
|---|---|
| [start.py](../scripts/start.py)、[development/](../scripts/development/) | 解析数据集位置，准备服务并检查就绪状态；`environment.py` 读取环境配置，`checks.py` 检查数据库和模型。 |
| [database.py](../scripts/database.py)、[knowledge.py](../scripts/knowledge.py)、[ingestion/](../scripts/ingestion/) | 数据库迁移与角色配置；知识库计划、构建和校验。`corpus.py` 核对清单，`pipeline.py` 执行构建，`runner.py` 装配资源并输出报告。 |
| [evaluation/run.py](../scripts/evaluation/run.py)、[metrics.py](../scripts/evaluation/metrics.py) | 筛选题型、对齐标注小节、跑纯向量基线；计算命中率、召回率、倒数排名和完全召回率。 |
| [analysis.py](../scripts/evaluation/analysis.py) | 分析开发集报告，检查目标排名、同源重复和前 10 个候选去重后的变化。 |
| [compare.py](../scripts/evaluation/compare.py)、[holdout.py](../scripts/evaluation/holdout.py) | 开发集比较 12 组配置，测试集比较 3 套固定方案并独立计时。`auto` 的选择规则见[检索设计](retrieval.md)。 |
| [test_metrics.py](../scripts/evaluation/test_metrics.py)、[test_hybrid.py](../scripts/evaluation/test_hybrid.py)、[check_agent.py](../scripts/evaluation/check_agent.py) | 分别验证计分、排序算法和 Agent 工具调用。集成测试用固定聊天响应触发本地检索，核对工具返回的片段和排名。 |

逐题报告保存在本地 `var/evaluation/`，运行事件保存在 `var/live/`。FlowPay 数据集需单独准备，评测环境和运行命令见[检索评测](evaluation.md)。
