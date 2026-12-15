# TraceClue · 支付事件排障助手

TraceClue 是一个基于 Agentic RAG 的支付事件排障助手。支付成功后，如果商户没有收到 Webhook 通知，Agent 可以根据支付编号查找事件，结合投递记录和日志定位失败环节，再查阅平台文档解释重试规则。

本项目基于 [KamaAgenticRAG](https://github.com/youngyangyang04/KamaAgenticRAG) 的多源调查工作流二次开发，使用 FlowPay 数据集，主要改进了文档检索、候选排序和离线评测流程。

[仓库导航](docs/project-structure.md) · [启动手册](docs/getting-started.md) · [系统架构](docs/architecture.md) · [检索设计](docs/retrieval.md) · [检索评测](docs/evaluation.md)

## 主要功能

- **多源排障**：Agent 根据已有线索选择下一步操作，可检索文档、查询业务记录或查阅日志。
- **混合检索**：BM25 和向量检索分别召回候选片段，RRF 合并排名，再限制每篇文档保留的分块数。
- **策略切换**：在输入框左下角选择自动、混合、关键词或向量检索。每条消息单独记录策略，中断后继续时沿用原设置。
- **调查轨迹**：打开「查看依据」，核对本轮使用的检索策略、工具参数和返回记录。
- **离线评测**：分别统计目标文档和证据小节的召回情况，比较不同策略的检索延迟。

## 技术栈

| 模块 | 技术选型 |
|---|---|
| 前端 | TypeScript、React、Vite、Tailwind CSS、shadcn/ui |
| 后端 | Python、FastAPI、Pydantic、Uvicorn |
| Agent | OpenAI SDK、Function Calling、自定义 Agent Loop |
| 文档检索 | BM25、向量检索、RRF 排名融合 |
| 文本嵌入 | Qwen3-Embedding-0.6B、Ollama |
| 数据存储 | PostgreSQL、pgvector、SQLite |
| 流式通信 | Server-Sent Events（SSE） |
| 部署 | Docker Compose |

## 快速启动

准备 Python 3.11+、Docker Compose v2、FlowPay 数据包和支持工具调用的 OpenAI 兼容聊天服务。聊天服务会收到提问和相关工具结果，请使用教学数据。

启动 Docker Desktop，在仓库根目录打开 PowerShell。首次使用时，若 `.env` 尚不存在，运行 `Copy-Item .env.example .env`。填写 `TRACECLUE_DATASET_ROOT` 和 `TRACECLUE_MODEL_API_KEY`，按需配置模型名称和服务地址。

```powershell
# 首次构建并启动
python .\scripts\start.py --build

# 后续启动
python .\scripts\start.py
```

启动后打开 [TraceClue](http://127.0.0.1:5173/) 或查看[代理健康状态](http://127.0.0.1:5173/api/health)。运行 `docker compose down` 停止服务并保留数据卷。端口配置和常见问题见[启动手册](docs/getting-started.md)。

## 检索效果评测

FlowPay 知识库包含 100 篇文档、712 个分块。评测选取 120 道单文档和跨文档问题，其中 24 道用于比较检索配置，96 道用于测试。Recall@5 衡量每道题前 5 个分块覆盖的标注目标比例，再对所有题目取平均。

| 检索策略 | 文档 Recall@5 | 证据小节 Recall@5 |
|---|---:|---:|
| 向量检索 | 51.56% | 32.29% |
| BM25，每篇最多 2 块 | 58.85% | **52.60%** |
| 混合检索，每篇最多 3 块 | **65.63%** | 51.56% |

混合检索每路取 30 个候选分块，按 RRF 得分排序。测试集上，混合检索的文档召回率最高，BM25 的证据小节召回率最高。

[评测方法与结果](docs/evaluation.md) · [开发集摘要（JSON）](docs/results/dev-summary.json) · [测试集摘要（JSON）](docs/results/test-summary.json)

## License

[MIT](LICENSE)
