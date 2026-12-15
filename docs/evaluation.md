# 检索性能评测

[项目首页](../README.md) · [检索实现](retrieval.md) · [评测源码](../scripts/evaluation/)

## 1. 实验环境

各策略共用 FlowPay v1 知识库 `flowpay_docs_v1_qwen3_06b` 的 100 篇文档、712 个分块。向量检索使用 Qwen3-Embedding-0.6B 生成 1024 维向量，由 pgvector 按余弦相似度排序。BM25 使用内存倒排索引，参数为 `k1=1.5`、`b=0.75`。混合检索用 RRF 融合两路排名，平滑常数 `k=60`。

## 2. 数据集与评价指标

题目来自 `benchmark/resolved/resolved_blueprints.jsonl`，证据标注来自 `evidence_resolution.jsonl`。沿用 FlowPay 的开发集和测试集划分。

| 题型 | 开发 | 测试 |
|---|---:|---:|
| simple_retrieval | 14 | 56 |
| multi_document | 10 | 40 |

离线评测直接使用原题检索。先截取前 K 个分块，再按文档 ID 或「文档 ID + 小节标题」匹配标注。同一目标重复命中只计一次，仍占用原排名位置。

| 指标 | 每题计分方式，最终逐题等权平均 |
|---|---|
| Recall@K | 命中的不同目标数除以标注目标数 |
| Hit@K | 至少命中一个目标计 1，否则计 0 |
| Full Recall@K | 命中全部目标计 1，否则计 0 |
| MRR@K | 首个目标排名的倒数，未命中计 0 |

FlowPay 给纯标题小节编号，知识库分块器跳过纯标题，还会拆分长节。评测程序参考上游 `scripts/benchmark/evidence.py`，按文档 ID 和 Markdown 小节标题对齐证据。开发集 2 条、测试集 5 条纯标题标注按小节未命中计分。

## 3. 检索策略对比

开发集比较 12 组配置，每路召回 30 块。Cap 表示每篇文档最多保留的分块数。每格依次为文档和证据小节的 Recall@5（%）。

| 策略 | 不限制 | Cap1 | Cap2 | Cap3 |
|---|---:|---:|---:|---:|
| Dense | 56.25 / 31.25 | 66.67 / 27.08 | 58.33 / 25.00 | 58.33 / 22.92 |
| BM25 | 52.08 / 43.75 | 62.50 / 39.58 | 62.50 / 50.00 | 52.08 / 43.75 |
| RRF | 54.17 / 41.67 | 68.75 / 35.42 | 66.67 / 41.67 | 62.50 / 47.92 |

原始向量检索的前 5 个分块平均来自 2.875 篇文档。混合检索将每篇上限从 1 块放宽到 3 块后，文档 Recall@5 从 68.75% 降至 62.50%，小节 Recall@5 从 35.42% 升至 47.92%。测试集采用 Cap3，以保留同一文档内更多相关小节。

在 `FP-BM-SR-0001` 中，目标文档 `KB-BR-001` 在 BM25 排名第 4，融合后落到前 5 名之外。逐题分析脚本 `analysis.py` 使用原始前 10 块进行重排，开发集对照脚本使用每路 30 个候选。

## 4. 测试集评测结果

2026-12-15，在 96 道题上比较三种固定策略。原始向量检索取 10 块，其余方案每路取 30 块，筛选后最多返回 10 块。各策略预热一次，逐题轮换执行顺序。计时从提交查询到返回候选为止，向量通道包含模型推理和数据库查询，BM25 使用已建好的内存索引。

| 策略 | 文档@5 | 小节@5 | 文档@10 | 小节@10 | P50 / P95（ms） |
|---|---:|---:|---:|---:|---:|
| Dense | 51.56% | 32.29% | 67.19% | 47.92% | 237.82 / 371.47 |
| BM25 + Cap2 | 58.85% | 52.60% | 73.96% | 64.58% | 0.74 / 1.12 |
| RRF + Cap3 | 65.63% | 51.56% | 82.29% | 67.19% | 251.05 / 376.46 |

BM25 的小节 Recall@5 最高。混合检索在文档 Recall@5 和两项 Recall@10 上领先，后端据此选用混合检索作为默认策略。

与原始向量检索相比，混合方案的文档和小节 Recall@5 分别提高 14.06 和 19.27 个百分点（按未舍入的均值计算），P95 检索延迟从 371.47 ms 增至 376.46 ms。

## 5. 端到端测试

2026-12-15，通过 `5173/api` 建立两个独立会话，使用 `deepseek-flash` 和 `hybrid`。两道开发题都询问网络超时后以相同参数和 Idempotency Key 重试是否会重复创建 Payment，跨文档题还要求给出处理方式。Agent 可改写查询并读取全文。

| 题目 | 工具调用 | 回答与证据 |
|---|---|---|
| 单文档 `FP-BM-SR-0061` | 1 次 `search_documents` | 命中并引用 `KB-API-033#c003`。回答指出同一作用域内使用相同键和参数，24 小时内返回首次结果。 |
| 跨文档 `FP-BM-MD-0062` | 检索 2 次，全文读取 `KB-BR-008` | 回答说明复用首次结果并保持参数一致。指定证据命中 1/2：找到 `KB-BR-008#c005`，缺少 `KB-API-033#c003`，未通过完整证据检查。 |

## 6. 运行评测

按[启动手册](getting-started.md)准备解压后的数据集、数据库和模型，在项目根目录执行以下命令。离线评测使用本地嵌入服务。

```powershell
python scripts/start.py
docker compose run --rm --no-deps -T backend python -m unittest scripts.evaluation.test_metrics scripts.evaluation.test_hybrid scripts.evaluation.check_agent
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.run --split dev
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.compare
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.holdout
```

## 7. 实验结果文件

[开发集摘要](results/dev-summary.json)和[测试集摘要](results/test-summary.json)中的 `metrics` 按题等权平均，取值为 0 至 1。`rr` 对应 MRR，`doc_id` 和 `section` 分别表示文档和证据小节，`-capN` 表示每篇文档最多保留 N 块。测试集另记录延迟，单位为毫秒。

`var/evaluation/` 下的 `dense-dev-*.json`、`compare-dev-*.json` 和 `holdout-*.json` 分别保存向量基线、开发集对照和测试集报告。对比报告时核对 `manifest` 和模型版本。逐题重排时，将以下命令中的文件名替换为本次生成的基线报告名：

```powershell
docker compose run --rm --no-deps -T backend python -m scripts.evaluation.analysis var/evaluation/dense-dev-<时间戳>.json
```
