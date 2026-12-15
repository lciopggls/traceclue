# TraceClue · 支付事件排障助手

TraceClue 用 Agentic RAG 排查支付成功后未收到通知、投递失败及重试状态不明等问题。文档解释平台规则，交易记录与日志用来确认某笔业务实际发生了什么。在「查看依据」中可以核对查询参数、返回记录和本次检索策略。

基于 [KamaAgenticRAG](https://github.com/youngyangyang04/KamaAgenticRAG) 的多源调查工作流和 FlowPay 教学快照二次开发。保留上游的 Agent Loop、业务工具、pgvector 检索与调用轨迹；新增 BM25、RRF 排名融合、同源分块限制、逐轮策略选择和双粒度离线评测。

[仓库导航](docs/project-structure.md) · [启动手册](docs/getting-started.md) · [架构](docs/architecture.md) · [检索设计](docs/retrieval.md) · [实验与复现](docs/evaluation.md)

## 本地启动

需要 Python 3.11+、Docker Compose、兼容 OpenAI 的聊天服务。

先启动 Docker Desktop，在仓库根目录打开 PowerShell。默认宿主机端口为 `5173`（前端）、`18080`（API）、`55432`（数据库）。如果后端端口被占用或被 Windows 保留，可在 `.env` 设置 `TRACECLUE_API_PORT=18081` 再运行启动脚本。容器内部仍用 `backend:8000`。

**首次配置：** 仅在没有 `.env` 时运行 `Copy-Item .env.example .env`，填写 `TRACECLUE_DATASET_ROOT` 和 `TRACECLUE_MODEL_API_KEY`，按需设置模型名称及地址。已有 `.env` 请勿覆盖。首次构建运行 `python .\scripts\start.py --build`，脚本会准备数据库并下载所需镜像和嵌入模型。

**日常启动或中断后继续：** 保留已有配置和数据卷，运行：

```powershell
python .\scripts\start.py
```

脚本等待 API 和前端代理都就绪。打开 [TraceClue](http://127.0.0.1:5173/)，或检查[代理健康状态](http://127.0.0.1:5173/api/health)。停止服务用 `docker compose down`，默认保留数据卷。聊天调用会把提问和相关工具结果发送给配置的模型服务，请使用教学数据。

## 选择检索策略

输入框左下角可选自动、混合、关键词或向量检索。自动模式按输入形式选择策略；需要复现实验时请明确选择「混合检索」。每条消息单独记录策略，中断后继续沿用原设置。

| 96 道 FlowPay 测试题 | 文档 Recall@5 | 证据小节 Recall@5 |
|---|---:|---:|
| 原始向量检索 | 51.56% | 32.29% |
| BM25，每篇最多 2 块 | 58.85% | **52.60%** |
| 混合检索，每篇最多 3 块 | **65.63%** | 51.56% |

这里衡量一次检索返回的前 5 个分块对标注目标的覆盖度，不代表自动模式或最终回答准确率。

JSON 摘要：[开发集 12 组对照](docs/results/dev-summary.json) · [测试集 3 组对照](docs/results/test-summary.json)。逐题记录仅在本地保存。

### 数据库迁移报错

如果出现 `No 'script_location' key found in configuration`，先检查 [backend/alembic.ini](backend/alembic.ini) 是否存在，以及其中的 `[alembic]` 节是否包含 `script_location = %(here)s/migrations`。这是容器定位迁移脚本所需的配置。恢复该文件后，重新运行 `python .\scripts\start.py` 即可；无需删除数据库卷或重建镜像。

## 验收案例

提问：`acct_bg_001 生产环境的 pay_bg_001_0003 成功了，但一直没收到通知，为什么？`

以下是教学快照的预期结果，不是本仓库的运行报告：

- 默认对话视图：首次投递收到 HTTP 500，已安排重试；不能据此断言最终送达。
- 查看依据：核对事件 `evt_bg_001_0003` 与投递查询入参一致，再核对该投递的尝试记录、`status=retrying` 和非空 `next_attempt_at`。
- 文档说明哪些错误通常可重试，投递记录才说明这笔通知是否已安排重试。

保留上游 [MIT 许可](LICENSE)。
