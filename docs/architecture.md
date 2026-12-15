# 一轮排障如何执行

[项目首页](../README.md) · [检索设计](retrieval.md) · [评测](evaluation.md)

```text
React 聊天页 → Vite /api 代理 → FastAPI → SessionManager
                                          ↓
                              S3Workflow / Agent Loop
                               ├─ 文档检索、全文回查 → pgvector、Ollama、BM25
                               ├─ 业务查询 → FlowPay 结构化快照
                               └─ 日志查询 → FlowPay 日志快照
                                          ↓
                      事件记录 → SSE → 对话结论、查看依据
```

1. [聊天页](../frontend/src/components/chat-panel.tsx)发送问题和 `retrieval_strategy`。浏览器访问 `5173/api`；Compose 代理使用容器地址 `backend:8000`。宿主机映射的 API 端口只用于直接访问。
2. [会话管理器](../backend/src/traceclue/core/execution/manager.py)检查请求 ID、运行状态和数据版本，保存本轮配置。`requested_strategy` 是用户选择，`retrieval_strategy` 是解析后的策略。继续中断任务时复用原策略。
3. [多源工作流](../backend/src/traceclue/workflows/s3.py)向模型提供查询工具。模型根据已有线索选择工具，用上一步返回的 ID 继续查询。业务查询缺少账户或环境时，先请用户补充信息。
4. [运行资源](../backend/src/traceclue/core/execution/resources.py)复用数据库连接和 BM25 索引。每轮检索客户端单独绑定策略和追踪器。
5. [前端轨迹](../frontend/src/trace.ts)按步骤展示模型请求、工具调用和检索事件。展开 `knowledge.request` 查看实际策略，展开 `knowledge.response` 查看返回的片段。

## 核对一笔通知

先用支付编号查事件，再按事件编号查投递记录，最后用投递编号查每次尝试的结果。HTTP 500 表示本次投递失败。状态为 `retrying` 且 `next_attempt_at` 有值时，平台已安排重试。最终送达情况看后续投递记录。
