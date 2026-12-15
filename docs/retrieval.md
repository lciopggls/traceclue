# 检索策略与实现

[项目首页](../README.md) · [实验对照](evaluation.md)

## 选择与覆盖

聊天框默认发送 `auto`。API 可在 `POST /api/sessions/{id}/messages` 中提交 `request_id`、`content` 和下列 `retrieval_strategy`。省略策略时使用 [local.toml](../backend/configs/local.toml) 中的 `hybrid`，可由 `TRACECLUE_RETRIEVAL_STRATEGY` 覆盖为 `dense`、`bm25` 或 `hybrid`。

| 模式 | 适用输入或实现 |
|---|---|
| `auto` | 整条消息是 `FP-4041`、`payment_id` 或 `HTTP 500` 等受支持格式时用 BM25；句中含这些模式时用混合检索；其余用向量检索。按用户消息判断一次，不逐次判断模型改写的查询。 |
| `dense` | Qwen3-Embedding-0.6B 生成 1024 维向量，pgvector 以 `1 - 余弦距离` 降序排列。 |
| `bm25` | 倒排索引取 30 个候选，同一文档最多保留 2 个分块。 |
| `hybrid` | BM25 与向量检索各取 30 个候选，按 Chunk ID 融合，同一文档最多保留 3 个分块。 |

上述候选深度针对 Agent 文档工具的 1 至 10 条返回范围。带非空元数据过滤或查询其他集合时，[客户端](../backend/src/traceclue/core/knowledge/client.py)走带约束的向量检索；实际策略以检索事件为准。

## 如何得到最终排名

- [原始切分](../backend/src/traceclue/core/knowledge/documents.py)：按 Markdown 标题分节，保留标题路径，跳过纯标题节；长节按字符窗口切分，不重叠，含前缀最多 1000 字符。实验使用原有 100 篇文档、712 个分块，不更改切分。
- [BM25](../backend/src/traceclue/core/knowledge/hybrid.py)：后端装配资源时一次性构建内存索引。使用 NFKC 和大小写归一化，中文取相邻双字，保留 `fp-4041`、`payment_id` 等词项。预计算权重，`k1=1.5`、`b=0.75`。查询时去掉向量模型指令前缀，累加不同词项的分值。
- RRF：每个分块在每一路的贡献为 `1/(60 + 排名)`，排名从 1 开始，未入选贡献为 0。同一分块在同一路只计一次。两路分值尺度不同，因此不直接相加原始相似度与 BM25 分数。
- 限制同源分块：按融合排名遍历，超过单篇上限的候选跳过，继续向后取，直至达到请求数量或候选耗尽。先融合再按文档计数，避免强制每篇仅保留一块而丢失证据。

返回分数只在同一策略内用于排序，不是答案置信度。内存索引适用于当前规模；更换知识集合后需重启后端重建索引。
