# FlowPay 检索评测与复现

[项目首页](../README.md) · [检索实现](retrieval.md) · [评测源码](../scripts/evaluation/)

## 数据与口径

沿用 FlowPay v1 的 `benchmark/resolved/resolved_blueprints.jsonl` 题目和 `evidence_resolution.jsonl` 标注。知识库 `flowpay_docs_v1_qwen3_06b` 包含 100 篇文档、712 个分块。使用 Qwen3-Embedding-0.6B、1024 维、pgvector 余弦排序。没有重新切分或训练模型。

| 题型 | 开发 | 测试 |
|---|---:|---:|
| simple_retrieval | 14 | 56 |
| multi_document | 10 | 40 |

使用原题直接检索，不让聊天模型改写问题。先取前 K 个分块，再按文档 ID 或「文档 ID + 小节标题」匹配去重。每题 Recall = 命中的不同目标数 / 标注目标数，最终逐题等权平均。Hit 看至少命中一个，Full 看全部命中，MRR 取首个命中排名倒数的均值，未命中计 0。

Benchmark 把纯标题也计入编号，实际分块器会跳过它，且长节可拆成多块。参考上游 `scripts/benchmark/evidence.py`，通过 Markdown 小节标题对齐，不能直接比较块号。开发集 2 条、测试集 5 条纯标题标注按小节未命中保留。早期直接按块号得到的 6.25% 不可用于比较。

## 开发集：12 组对照

表内为文档 / 小节 Recall@5（%）。每路召回 30 块，Cap 表示每篇文档最多保留的分块数。

| 策略 | 不限制 | Cap1 | Cap2 | Cap3 |
|---|---:|---:|---:|---:|
| Dense | 56.25 / 31.25 | 66.67 / 27.08 | 58.33 / 25.00 | 58.33 / 22.92 |
| BM25 | 52.08 / 43.75 | 62.50 / 39.58 | 62.50 / 50.00 | 52.08 / 43.75 |
| RRF | 54.17 / 41.67 | 68.75 / 35.42 | 66.67 / 41.67 | 62.50 / 47.92 |

原始 Top 5 平均覆盖 2.875 篇文档。严格去重会损失同一篇内的目标小节。例如 `FP-BM-SR-0001` 的目标文档 `KB-BR-001` 在 BM25 第 4 名，融合后未进入前 5。不能假设混合方案每题都更好。`analysis.py` 只重排原始前 10 块，与上表 30 候选的实验不同。

## 测试集：固定三套参数

2026-12-15，BM25 使用 k1=1.5、b=0.75；RRF k=60。原始向量取 10 块；其他策略每路取 30 块，融合或限制后最多取 10 块。每项预热一次，每题轮换执行顺序。表内召回率均为宏平均。

| 策略 | 文档@5 | 小节@5 | 文档@10 | 小节@10 | P50 / P95（ms） |
|---|---:|---:|---:|---:|---:|
| Dense | 51.56% | 32.29% | 67.19% | 47.92% | 237.82 / 371.47 |
| BM25 + Cap2 | 58.85% | 52.60% | 73.96% | 64.58% | 0.74 / 1.12 |
| RRF + Cap3 | 65.63% | 51.56% | 82.29% | 67.19% | 251.05 / 376.46 |

BM25 的小节@5 最高，混合方案的文档@5 和两项 @10 更高。后端默认策略选择参考了测试集表现。结果比较整套策略，不能归因于单个组件。延迟不含索引构建、聊天模型和页面渲染；BM25 使用内存索引，向量通道包含模型与数据库请求。未评估自动路由或生产并发。

## 复现

结果摘要：[开发集](results/dev-summary.json) · [测试集](results/test-summary.json)。`metrics` 中各项为 0 至 1 的逐题宏平均，`rr` 的平均值即 MRR。`doc_id` 为文档级，`section` 为证据小节级，`-capN` 表示同源文档最多保留 N 块。延迟以毫秒为单位，仅测试集记录。摘要不含逐题内容。

从项目根目录执行。先按[启动手册](getting-started.md)准备解压后的数据集、数据库和模型。下列离线命令不调用外部聊天服务。

```powershell
python scripts/start.py
docker compose run --rm --no-deps -T backend python -m unittest scripts.evaluation.test_metrics scripts.evaluation.test_hybrid scripts.evaluation.check_agent
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.run --split dev
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.compare
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.holdout
```

报告保存在 `var/evaluation/`（Git 忽略）。依次查看 `dense-dev-*.json`、`compare-dev-*.json` 和 `holdout-*.json`。逐题重排可运行 `docker compose run --rm --no-deps -T backend python -m scripts.evaluation.analysis var/evaluation/dense-dev-<时间戳>.json`，替换为本次生成的文件名。对比时核对 `manifest` 和模型版本。

## 真实模型抽查：仅两题

2026-12-15，通过 `5173/api` 新建两个独立会话，显式选择 `hybrid`，模型返回 `deepseek-flash`。在页面复核时选择混合检索，分别提交下列开发集原题，检查「查看依据」。模型可改写查询和读取全文，结果不等于单次离线排名。

**单文档 FP-BM-SR-0061**：想咨询一个问题：这个账户在网络超时后用相同参数和相同 Idempotency Key 重试创建那笔支付。是否会创建第二个 Payment？

调用 `search_documents` 一次，命中并引用 `KB-API-033#c003`（示例）。回答说明同一作用域、相同键和参数、24 小时内返回首次结果，不重复创建。规则与标注一致。

**跨文档 FP-BM-MD-0062**：客户反馈这个账户在网络超时后用相同参数和相同 Idempotency Key 重试创建那笔支付。这种情况应该如何判断：是否会创建第二个 Payment？同时应该采取什么处理方式？

检索两次并全文读取 `KB-BR-008`。回答说明首次结果复用和保持参数一致，但仅命中两处指定证据中的 `KB-BR-008#c005`，缺少 `KB-API-033#c003`。按完整证据标准未通过。两题均完成对话，不据此推算端到端准确率。
