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
3. [多源工作流](../backend/src/traceclue/workflows/s3.py)向聊天模型提供工具。模型可按需查询、继续调查或回答，并非每题都查所有来源。查询新记录需要的 ID 来自上一步结果；缺少账户或环境时应先澄清。
4. [运行资源](../backend/src/traceclue/core/execution/resources.py)复用数据库连接和 BM25 索引。每轮检索客户端绑定本轮追踪器，不修改其他会话的策略。
5. [前端轨迹](../frontend/src/trace.ts)把模型请求、工具调用和检索事件投影为可展开的步骤。排查回答时先看是否确实调用了工具，再核对 `knowledge.request` 的实际策略和 `knowledge.response` 返回的片段。

## 核对一笔通知

支付成功只能说明交易状态。用支付编号查事件，再按返回的事件编号查投递及尝试记录。HTTP 500 表示某次尝试失败；`retrying` 和 `next_attempt_at` 才支持已安排重试的判断。没有后续成功记录时，不应声称已最终送达。
