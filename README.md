# TraceClue

本项目是一个多源调查工作流的 Agentic RAG 助手。首版用于支付排障：结合文档规则、交易记录和投递日志作答。在「查看依据」中可核对实际工具输入和输出。

## 本地启动

需要 Python 3.11+、Docker Compose、兼容 OpenAI 的聊天服务。

先启动 Docker Desktop，等引擎就绪，然后在仓库根目录打开 PowerShell。确认其他项目没有占用 `5173`、`8000` 和 `55432`。

**首次配置：** 仅在没有 `.env` 时运行 `Copy-Item .env.example .env`，填写 `TRACECLUE_DATASET_ROOT` 和 `TRACECLUE_MODEL_API_KEY`，按需设置模型名称及地址。已有 `.env` 请勿覆盖。首次构建运行 `python .\scripts\start.py --build`，脚本会准备数据库并下载所需镜像和嵌入模型。

**日常启动或中断后继续：** 保留已有配置和数据卷，运行：

```powershell
python .\scripts\start.py
```

启动完成后打开 [TraceClue](http://127.0.0.1:5173/)。停止服务用 `docker compose down`，默认保留数据卷。

### 数据库迁移报错

如果出现 `No 'script_location' key found in configuration`，先检查 [backend/alembic.ini](backend/alembic.ini) 是否存在，以及其中的 `[alembic]` 节是否包含 `script_location = %(here)s/migrations`。这是容器定位迁移脚本所需的配置。恢复该文件后，重新运行 `python .\scripts\start.py` 即可；无需删除数据库卷或重建镜像。

## 验收案例

提问：`acct_bg_001 生产环境的 pay_bg_001_0003 成功了，但一直没收到通知，为什么？`

以下是教学快照的预期结果，不是本仓库的运行报告：

- 默认对话视图：首次投递收到 HTTP 500，已安排重试；不能据此断言最终送达。
- 查看依据：核对事件 `evt_bg_001_0003` 与投递查询入参一致，再核对该投递的尝试记录、`status=retrying` 和非空 `next_attempt_at`。
- 文档说明哪些错误通常可重试，投递记录才说明这笔通知是否已安排重试。

保留上游 [MIT 许可](LICENSE)。
