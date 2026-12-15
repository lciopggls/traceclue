# TraceClue 项目启动手册

本手册适用于首次在本机运行 TraceClue。获取项目源码并解压或检出后，在终端进入包含 `compose.yaml`、`.env.example` 和 `scripts/` 的目录。下文命令均从这个目录执行，不要求将项目放在指定位置。

## 1. 准备环境

| 需要准备 | 未安装时怎么做 |
| --- | --- |
| Python（建议 3.12） | 从 [Python 官网](https://www.python.org/downloads/) 安装。Windows 安装时可勾选将 Python 加入 `PATH`；安装后重新打开终端。 |
| Docker 和 Docker Compose v2 | Windows 或 macOS 安装并启动 [Docker Desktop](https://docs.docker.com/desktop/)。Linux 可按官方说明安装 [Docker Engine](https://docs.docker.com/engine/install/) 和 [Compose 插件](https://docs.docker.com/compose/install/linux/)，并确保当前用户能运行 Docker 命令。 |

前端、后端、数据库和嵌入服务在容器中运行，无需在宿主机另外安装 Node.js、PostgreSQL 或 Ollama。

- 准备单独获取的项目数据包，以及支持工具调用（Function Calling）的 OpenAI 兼容聊天模型服务和对应的 API 密钥。数据包不随仓库分发。
- 确保本机端口 `5173`（前端）、`18080`（后端）和 `55432`（数据库）可用。首次启动需要联网拉取镜像和嵌入模型。

```text
python --version
docker version
docker compose version
```

如果 `python` 不可用，Windows 可检查 `py --version`，macOS/Linux 可检查 `python3 --version`，确认版本后将下文的 `python` 替换为可用命令。`docker version` 应同时显示 Client 和 Server；`docker compose version` 应显示 Compose v2。

## 2. 首次配置与启动

仅当 `.env` 不存在时，从模板创建。已有 `.env` 不要覆盖。

Windows PowerShell：

```powershell
if (-not (Test-Path -LiteralPath '.env')) {
    Copy-Item -LiteralPath '.env.example' -Destination '.env'
}
```

macOS/Linux：

```sh
if [ ! -e .env ]; then
    cp .env.example .env
fi
```

在 `.env` 中填写：

| 变量 | 用途 |
| --- | --- |
| `TRACECLUE_DATASET_ROOT` | 填写 `.zip`、`.tar.gz` 或解压目录相对于项目根目录的位置。例如，数据目录与项目目录并列时填 `../flowpay-dataset-v1`，压缩包与项目目录并列时可填 `../flowpay-dataset-v1.zip`（按实际包名修改）。脚本会在数据包所在目录解压，需要对该目录有写权限。 |
| `TRACECLUE_MODEL_API_KEY` | 聊天模型服务的 API 密钥。不要提交 `.env` 或把密钥贴到日志、截图中。 |
| `TRACECLUE_MODEL_BASE_URL`、`TRACECLUE_MODEL_NAME` | 可选。切换服务时填对应的 API 地址和模型名，留空使用仓库默认配置。`localhost` 和 `127.0.0.1` 在容器内指向容器自身；若聊天服务运行在 Windows 宿主机，可用 `host.docker.internal`。 |

嵌入服务使用项目配置的 Ollama 模型；默认无需修改。知识库中的预计算向量与指定模型版本绑定，不要为绕过版本校验而随意更换模型配置。

```text
python scripts/start.py --build
```

脚本会检查数据集、启动数据库、在知识库尚未就绪时执行迁移和导入、准备并校验嵌入模型，最后启动前端和后端。首次运行耗时取决于镜像和模型下载速度。

## 3. 检查启动结果

1. 打开 [TraceClue](http://127.0.0.1:5173/)；页面应能加载并显示对话入口。
2. 打开[后端健康接口](http://127.0.0.1:18080/api/health)和[前端代理健康接口](http://127.0.0.1:5173/api/health)。两者均应返回 `{"status":"ok"}`。自定义端口时以启动脚本输出为准。健康检查不调用聊天模型。
3. 用 [README 中的验收案例](../README.md#验收案例) 发起一次对话，在「查看依据」中核对查询条件与返回记录。README 中记录的是预期结果，不是本次实际运行报告。

```text
docker compose ps -a
```

`dataset-init` 和 `ollama-init` 是一次性初始化服务；显示 `Exited (0)` 属正常现象。

## 4. 日常启动与停止

```sh
# 日常启动或中断后重试
python scripts/start.py

# 查看前端和后端日志；Ctrl+C 停止跟踪，不会停止容器
docker compose logs --tail 100 -f backend frontend

# 停止并移除容器，保留命名数据卷
docker compose down
```

修改 Dockerfile 或容器依赖后，可用 `python scripts/start.py --build` 重新构建。日常停止不要加 `-v`，以免移除数据库和模型数据卷。

## 5. 常见问题

| 现象 | 排查方法 |
| --- | --- |
| Docker 无法连接引擎 | 确认 Docker Desktop 或 Docker Engine 已启动，执行 `docker version` 检查是否同时显示 Client 和 Server。Linux 如提示权限不足，检查当前用户是否有权访问 Docker。 |
| 后端端口被占用或 Windows 拒绝绑定 | 通过 `docker ps` 查看占用，Windows 上用 `netsh interface ipv4 show excludedportrange protocol=tcp` 查看保留范围。在 `.env` 设置可用端口，如 `TRACECLUE_API_PORT=18081`，重新执行 `python scripts/start.py`，不用改容器内的 8000。 |
| 提示数据集路径无效或无法导入知识库 | `TRACECLUE_DATASET_ROOT` 应指向包含 `data/knowledge` 和 `benchmark/design` 的根目录，或对应压缩包。首次导入还需要该根目录下的 `postgres/flowpay_knowledge.dump`。 |
| 报 `No 'script_location' key found in configuration` | 检查 [backend/alembic.ini](../backend/alembic.ini) 的 `[alembic]` 节中是否有 `script_location = %(here)s/migrations`，恢复正确配置后重新启动。 |
| 嵌入模型下载失败或版本不匹配 | 查看 `docker compose logs --tail 100 ollama ollama-init`。先区分下载失败与模型版本不一致；版本不一致时应使用与知识库向量匹配的版本。 |
| 页面打开成功，但提问失败 | 查看 `docker compose logs --tail 100 backend`，核对聊天服务的密钥、模型名、容器内可达的 API 地址，以及模型是否支持工具调用。 |
