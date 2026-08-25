# 工业界 GraphRAG 方案与开源工程栈调研（2026-08）

> 总览与结论见 [README.md](./README.md)。
> 调研日期：2026-08-25。所有 GitHub 活跃度数据（star 数、最后 push 时间、release 时间）为该日通过 GitHub API 实测。
> 本文用于评估 **MemGraphRAG**（厦门大学，KDD'26）相对于工业界现成方案的定位差距。
>
> **证据标准**：凡标注"未核实"的条目，表示没有找到一手厂商文档或代码证据。凡涉及"是否有 schema 归纳 / 冲突消解"的判断，均以厂商官方文档或源码为准，不采信第三方博客。

---

## 0. 先说结论（TL;DR）

1. **企业落地 GraphRAG 的主流选择已经不是 Microsoft GraphRAG。** 该项目 README 自己声明"largely in maintenance mode, and won't be accepting new PRs or implementing new features"，且明确写着"not an officially supported Microsoft offering"。它仍在发版（v3.1.2，2026-08-21），但只做 bugfix 和依赖升级。配套的 `Azure-Samples/graphrag-accelerator` 仓库**已归档**（2025-05-27 最后一次 push）。
2. **真正 GA 的托管 GraphRAG 只有少数几个**：Amazon Bedrock Knowledge Bases GraphRAG（2025-03 GA）、Neo4j Aura Agent（2026-02-03 GA）、腾讯云 ADP 知识图谱 GraphRAG（2026-04 上线）、阿里云 AnalyticDB for PostgreSQL GraphRAG 服务、FalkorDB GraphRAG Server（托管 SaaS）。其余多为"图数据库 + 参考架构 + SDK"的自建模式。
3. **微软自己的产品化方向已经从 GraphRAG 转向 agentic retrieval**：Foundry IQ（构建在 Azure AI Search 之上）于 2026 年 GA，是多源 agentic retrieval 而**不是** graph-based RAG。Azure AI Search **没有** GA 的 GraphRAG 功能。
4. **社区确实转向了轻量方案**：LightRAG 已有 39,147 star，**超过** Microsoft GraphRAG 的 35,662 star，且仍在高频迭代（v1.5.7rc2，2026-08-19）。而 nano-graphrag（2026-01 最后提交）、fast-graphrag（2025-11 最后提交）已基本停滞。
5. **MemGraphRAG 的两个卖点在工业界的覆盖情况**：
   - **(a) 自动归纳 type-level 本体 / schema** — **有多家做到了**，且是产品级功能：Neo4j `SchemaFromTextExtractor`（且是默认模式）、FalkorDB `Ontology.from_sources()` + ontology evolution、腾讯 Youtu-GraphRAG 的 schema-guided agent、LlamaIndex `SchemaLLMPathExtractor`（但需手工给 schema）。**这不是差异化优势。**
   - **(b) 构建期知识冲突检测与消解** — **几乎没有人做**。唯一在生产产品中做到的是 **Zep / Graphiti** 的时序矛盾消解（LLM 判定矛盾 → 设置 `invalid_at`/`expired_at` 使旧边失效）。其余厂商做的是 **entity resolution（实体去重）**，这是**不同的问题**——去重解决"IT"和"Information Technology"是同一实体，冲突消解解决"X 的 CEO 是 A"和"X 的 CEO 是 B"哪个对。Cognee 官方 issue 明确承认它没有冲突消解，用的是 first-write-wins。**这是 MemGraphRAG 真正的差异化点。**

---

## 1. 云厂商 / 大厂

### 1.1 Microsoft GraphRAG（开源库）

| 项 | 内容 |
|---|---|
| 厂商 | Microsoft Research |
| 开源/商业 | 开源，MIT |
| 成熟度 | **维护模式（maintenance mode）**，非停滞但不接受新功能 |
| 活跃度实测 | 35,662 star / 最后 push 2026-08-24 / 最新 release v3.1.2（2026-08-21）/ 未归档 |
| 核心机制 | LLM 抽实体关系 → Leiden 社区检测 → 多层级社区摘要 → Local / Global / DRIFT / Basic 四种检索 |
| 链接 | https://github.com/microsoft/graphrag · https://microsoft.github.io/graphrag/ |
| schema 自动归纳 | **无 type-level 本体归纳**。有 `prompt-tune`（auto-tuning）能根据语料自动生成抽取 prompt 和实体类型建议，但产出的是 prompt 模板，不是可用于检索的 schema 层 |
| 冲突消解 | **无** |
| 增量更新 | **有**，CLI 有 `graphrag update` 命令（`packages/graphrag/graphrag/cli/main.py:196`），会把新索引写到 `update_output` 目录 |

**README 原文（关键证据）：**
> GraphRAG is a research project... This project is largely in maintenance mode, and won't be accepting new PRs or implementing new features. We'll perform bug fixes and dependency updates as appropriate, particularly to address CVEs as they arise.
> ...the provided code serves as a demonstration and is **not an officially supported Microsoft offering**.

**版本演进**：3.0.0（monorepo 拆分为 8 个包 `graphrag-llm` / `graphrag-cache` / `graphrag-storage` / `graphrag-vectors` 等，默认改用 LiteLLM）→ 3.1.x。升级需 `graphrag init --force`，跨大版本需跑迁移 notebook。

### 1.2 LazyGraphRAG

**这是一个需要澄清的点。** 网上有第三方博客（如 particula.tech）声称"LazyGraphRAG 已包含在开源 Microsoft GraphRAG 库 2.7.0+ 中"。**这个说法与代码不符**：

- `docs/query/overview.md` 列出的检索方式只有 Local Search / Global Search / DRIFT Search / Basic Search / Question Generation
- 源码目录 `packages/graphrag/graphrag/query/structured_search/` 下只有 `basic_search` / `drift_search` / `global_search` / `local_search` 四个子包
- CLI `main.py` 的 `SearchMethod` 枚举只有 LOCAL / GLOBAL / DRIFT / BASIC
- 全仓库对 "lazy" 的搜索命中只有：`docs/blog_posts.md`（指向 MSR 博客的链接）、`vector_store_factory.py`（lazy import）、`cosmos_table_provider.py`、`regex_extractor.py`——**没有任何 LazyGraphRAG 实现**

**LazyGraphRAG 的真实状态**：它是 MSR 的研究方法（2024-11 博客），**只在微软产品中落地，没有开源实现**。MSR 博客 2025-06-06 的编者按明确写道：

> If you would like to use LazyGraphRAG, the technology has been integrated into **Microsoft Discovery**, an agentic platform for scientific research built on Azure, and into **Azure Local** services as part of a public preview.

另一个一手证据是 Azure Arc 的 `Agentic Retrieval in Foundry Local` 发版说明（原名 Edge RAG enabled by Azure Arc，2026-06，扩展版本 `0.9.3` **[Preview]**）：
> Added deep search model search type for production-class LazyGraph RAG with industry-leading RAG inferencing quality.

| 项 | 内容 |
|---|---|
| 成熟度 | **研究方法 + 微软产品内的 Preview 功能，无开源实现** |
| 核心机制 | 不做前置摘要，把 LLM 调用推迟到查询期；用 relevance test budget 参数换质量 |
| 公开成本数据（MSR 自述） | 索引成本约为 full GraphRAG 的 **0.1%**（与 vector RAG 相当）；global query 成本约为 GraphRAG Global Search 的 1/700 |
| 链接 | https://www.microsoft.com/en-us/research/blog/lazygraphrag-setting-a-new-standard-for-quality-and-cost/ |
| schema 归纳 / 冲突消解 | 无 |

### 1.3 Azure 生态

| 产品 | 成熟度 | 说明 |
|---|---|---|
| **Azure AI Search** | GA（本体产品） | **没有 GA 的 GraphRAG 功能**。它是 GraphRAG 的向量存储后端之一（microsoft/graphrag 支持 Azure AI Search 作为 vector store）。官方 Discussion #905 里维护者的说法是："GraphRAG local search does depend on using a vector store such as Azure AI Search in order to find the seed entities" |
| **Foundry IQ** | **GA（2026-06）** | 微软当前的主推方案。构建在 Azure AI Search 之上的托管知识层，做的是 **agentic retrieval**（拆子查询 → 并行检索多源 → 语义重排 → 带引用合成），**不是 graph-based RAG**。稳定 REST API `2026-04-01`。支持 Work IQ / Fabric IQ / OneLake / SharePoint / Blob / Web / MCP 多源。<br>https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/what-is-foundry-iq |
| **Microsoft Discovery（Bookshelf）** | 产品功能 | 底层**确实是 GraphRAG**。官方文档："The Bookshelf uses an advanced technique developed by Microsoft Research called Graph Retrieval-Augmented Generation (GraphRAG)"。KG + 向量库存在客户订阅下的 Azure SQL DB。<br>**关键限制（官方原文）**："The product team also plans to support **incremental indexing**"——即**当前不支持增量索引**。<br>https://learn.microsoft.com/en-us/azure/microsoft-discovery/concept-bookshelf-knowledge-bases |
| **Azure HorizonDB** | 见官方文档 | Postgres 系产品，官方有 graph-augmented RAG 文档：pgvector+DiskANN 向量召回 → `azure_ai.rank()` 交叉编码器重排 → Apache AGE 图遍历 → RRF 融合 → LLM 生成，全流程在库内完成。<br>https://learn.microsoft.com/en-us/azure/horizondb/ai/graph-rag |
| **Fabric IQ Ontology** | **Preview**（Graph 与 Operations Agents 已 GA，Ontology 仍 preview） | 微软唯一的"本体层"产品。定义 entity types / properties / relationships / rules / actions，可从 Power BI semantic model 自动生成（bootstrap），支持 NL2Ontology 查询。<br>**注意**：这是**业务建模的本体**（人工/半自动定义 + 绑定到 OneLake 数据），**不是从非结构化语料自动归纳出的 type-level 本体**——和 MemGraphRAG 的 schema 层不是一回事。<br>https://learn.microsoft.com/en-us/fabric/iq/ontology/overview |
| `Azure-Samples/graphrag-accelerator` | **已归档** | 2,409 star，最后 push 2025-05-27，仓库状态 ARCHIVED |

### 1.4 Amazon Bedrock Knowledge Bases GraphRAG

| 项 | 内容 |
|---|---|
| 厂商 | AWS |
| 开源/商业 | 商业，全托管 |
| 成熟度 | **GA（2025-03-07）**，re:Invent 2024 发布 preview |
| 核心机制 | 指向 S3 → 自动分块 → LLM 抽实体（`CHUNK_ENTITY_EXTRACTION` enrichment strategy）→ 建 chunk / document / entity 三类节点 → 图与向量都存 Amazon Neptune Analytics → 检索时向量+图混合 |
| 链接 | https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-graphs-build.html · https://aws.amazon.com/blogs/machine-learning/announcing-general-availability-of-amazon-bedrock-knowledge-bases-graphrag-with-amazon-neptune-analytics/ |
| schema 自动归纳 | **无**。抽取策略固定为 `CHUNK_ENTITY_EXTRACTION`，可换构图模型（Claude 3 Haiku / Claude Haiku 4.5 / Nova 系列），但没有 type-level 本体归纳 |
| 冲突消解 | **无**（文档未提及） |
| 增量更新 | **有**。`start-ingestion-job` 增量 sync；另有 direct ingestion（`KnowledgeBaseDocuments` API），可直接增删改单个文档而无需整体 sync |
| 成本 | Neptune Analytics 按预置内存计费（AWS 示例约 $0.48/小时）+ Bedrock 的 embedding/LLM 调用费 |
| 坑 | 删除 knowledge base **不会**自动删除 Neptune Analytics 图，需手动删除否则持续计费；数据源**只支持 S3** |

**产品拆分注意**：GraphRAG 跑在 **Neptune Analytics**（内存分析引擎）上，不是 Neptune Database（事务型图库）。AWS 文档把这两者放在不同页面，容易混淆。

### 1.5 Google Cloud

| 项 | 内容 |
|---|---|
| 产品 | Spanner Graph（+ LangChain 集成）；Vertex AI RAG Engine 的 Spanner 模式 |
| 成熟度 | Spanner Graph 是 GA 的数据库产品；**GraphRAG 是参考架构 + LangChain 集成，不是一键开箱的托管 GraphRAG 服务** |
| 核心机制 | ISO GQL 查询接口；`SpannerGraphVectorContextRetriever`——向量搜索找到语义最近的节点，再从这些节点沿路径扩展 N hop；图与向量同库 |
| 链接 | https://cloud.google.com/spanner/docs/graph/overview · https://cloud.google.com/blog/products/databases/using-spanner-graph-with-langchain-for-graphrag · https://docs.cloud.google.com/architecture/gen-ai-graphrag-spanner |
| schema 归纳 / 冲突消解 | **均无**（构图靠 LangChain 的 `LLMGraphTransformer`） |

Google 官方架构文档明确定位：这是"reference architecture"，"doesn't provide specific guidance for designing and developing GraphRAG applications"。

---

## 2. 中国厂商

### 2.1 腾讯

**Youtu-GraphRAG（开源）+ 腾讯云 ADP GraphRAG（商业）——这是中国厂商里最完整的一条链路。**

| 项 | 内容 |
|---|---|
| 厂商 | 腾讯优图实验室 / 腾讯云 |
| 开源/商业 | 开源 + 云上企业版 |
| 成熟度 | 论文 ICLR 2026；开源仓库 1,250 star，**最后 push 2026-02-26（已放缓）**；**企业版 2026-02 上线腾讯云 ADP，产品更新日志记为 2026-04 正式发布** |
| 核心机制 | 四层架构，用一份 graph schema 把构图和检索垂直打通：<br>① schema-guided agent，用预定义 entity/relation/attribute types 约束抽取，并支持自动扩展<br>② dually-perceived community detection（拓扑 + 子图语义融合），构建四层知识树<br>③ agentic retriever，读懂 schema 后把复杂 query 拆成可并行的原子子查询 + 迭代反思<br>④ Anonymous Reversion 任务 + AnonyRAG 数据集，用于消除 LLM 知识泄漏对评测的干扰 |
| 论文自述效果 | 相比 SOTA 省 33.6% token（论文另一处提到 up to 90.71%），准确率高 16.62% |
| 链接 | https://github.com/TencentCloudADP/youtu-graphrag · https://arxiv.org/abs/2508.19855 · https://cloud.tencent.com/document/product/1759/128202 |
| **schema 自动归纳** | **有，且是核心卖点。** 论文的 ablation 显示：去掉 schema 后在知识密集的 AnonyRAG-CHS 上掉 7.27%。需要一个 seed schema，但支持自动扩展和跨域最小干预迁移 |
| 冲突消解 | **无**（论文和文档均未提及构建期冲突检测） |
| 云上产品能力 | ADP 文档（2026-02-12 更新）：支持三种 Graph Schema 配置方式、知识图谱可视化查看、图谱更新、图谱检索问答。**目前仅支持标准模式应用**，工作流和 Multi-Agent 模式待支持。当前版本图谱构建和检索基于**单个知识库** |

**这是 MemGraphRAG 最直接的对标对象**：同样强调 schema 层贯通构图与检索，同样是学术出身，但腾讯已经把它做到云产品上了。

### 2.2 蚂蚁 KAG / OpenSPG

| 项 | 内容 |
|---|---|
| 厂商 | 蚂蚁集团 |
| 开源/商业 | 开源（Apache-2.0 系） |
| 成熟度 | **活跃度明显放缓**：KAG 9,012 star，**最后一次 release 是 v0.8.0（2025-06-27），最后一次 commit 2026-01-28**；底层 OpenSPG 引擎 2,212 star，**最后 push 2025-07-05** |
| 核心机制 | kg-builder（知识构建，schema-constraint 分层抽取）+ kg-solver（混合推理引擎，static/iterative 双规划模式）+ kag-model。0.8 版内置 Outline / Summary / KnowledgeUnit / AtomicQuery / Chunk / Table 多种索引类型，每种有独立 Extractor 和 Retriever，由 IndexManager 管理；全面接入 MCP |
| 链接 | https://github.com/OpenSPG/KAG · https://github.com/OpenSPG/openspg |
| schema | **有 schema-constraint 的知识构建**，但是 OpenSPG 体系下的 **schema 约束**（预定义 SPG schema），偏向"用给定本体去约束抽取"，而非"从语料归纳本体"。KAG README 明确把自己定位为"克服 OpenIE 引入的 GraphRAG 的噪声问题" |
| 冲突消解 | 未找到明确的构建期冲突检测消解证据（**未核实**） |
| 成本优化 | 0.7 版引入"轻量级构建"模式，官方称知识构建 token 成本降低 **89%** |

**判断**：KAG 是技术上最接近"学术级严谨性"的中国开源方案，但社区活跃度在 2026 年明显下降，OpenSPG 引擎超过一年没有更新。用于生产需要谨慎评估长期维护风险。

### 2.3 阿里云

| 项 | 内容 |
|---|---|
| 产品 | **AnalyticDB for PostgreSQL 的 GraphRAG 服务**（`adbpg_graphrag` 插件） |
| 成熟度 | 云产品功能，有完整官方文档和 SQL API |
| 核心机制 | 内核 7.2.1.4+ 的 ADB-PG 7.0 实例自动装 `plpython3u` / `age` / `adbpg_graphrag` 插件。用 SQL 初始化：`SELECT adbpg_graphrag.initialize('{"llm_model":"qwen-max-2025-01-25","embedding_model":"text-embedding-v3"}')`；查询 `SELECT adbpg_graphrag.query('问题','hybrid')`。检索模式：`mix`（默认，向量+图谱）/ `local`（仅实体点）/ `global`（仅关系边）/ `hybrid`（实体点+关系边）。还提供决策树（tree）模式做多轮反问引导对话 |
| 链接 | https://help.aliyun.com/zh/analyticdb/analyticdb-for-postgresql/user-guide/use-the-graphrag-service |
| schema | **半自动**：初始化参数里可指定 `entity_types` 和 `relationship_types`，即**用户给定 schema 约束抽取**，不是自动归纳 |
| 冲突消解 | **无** |
| 百炼（Model Studio）知识库 | 百炼知识库主打向量/多模态检索、qwen3-rerank 重排，**没有独立的 GraphRAG 开关**；需要图能力时官方引导用 ADB-PG |

### 2.4 百度千帆

| 项 | 内容 |
|---|---|
| 产品 | 千帆知识库的"知识图谱"高级解析能力 |
| 成熟度 | 云产品功能，GA，有明确定价 |
| 核心机制 | 两层：<br>① **知识增强**：三元组知识抽取（如"百度发布新品" → `<百度, 发布, 新品>`）作为知识点，提升召回率<br>② **知识图谱检索增强**：需在上传文档或改配置时开启，检索时返回图谱信息，适用于跨文件总结性回答。**要求问答模型上下文长度 ≥ 32k** |
| 计费 | 知识库高级解析（含知识图谱构建）**¥0.4 / 标准页**，免费额度 100 标准页，2026-03-19 后新导入/重解析的文件生效。多项高级解析策略同时开启**不叠加收费** |
| 链接 | https://cloud.baidu.com/doc/qianfan/s/Imh4stpo0 · https://cloud.baidu.com/doc/qianfan/s/Zmlj32okw |
| schema 归纳 / 冲突消解 | **均无** |
| 图数据库 | BGraph（自研原生图引擎，Property Graph + Gremlin），是独立产品，不是 GraphRAG 服务 |

**这是目前找到的最透明的 GraphRAG 定价数据之一**（¥0.4/标准页），对成本测算有参考价值。

### 2.5 华为云

| 项 | 内容 |
|---|---|
| 产品 | ModelArts Versatile（AI 原生应用引擎）知识库支持 **GraphRAG 类型**；图引擎服务 GES 作为底层 |
| 成熟度 | 云产品功能。GES 是成熟商用产品（2018 年上线，已到 2.0 时代，支持百亿节点千亿边） |
| 核心机制 | 知识库 RAG 类型可选 VectorRAG / GraphRAG；选 GraphRAG 时默认"语义检索"方式。GES 提供 PageRank / k-core / 最短路径 / 标签传播等算法，兼容 Gremlin 3.4 + Cypher |
| 链接 | https://www.huaweicloud.com/intl/zh-cn/product/ges.html · https://support.huaweicloud.com/productdesc-ges/ges-productdesc-pdf.pdf |
| schema 归纳 / 冲突消解 | 未找到明确证据（**未核实**）。GES 产品文档提到知识图谱场景可"通过图上分析计算，合并相似本体，进行知识消歧"——这是**实体消歧**，不是事实冲突消解 |
| 路线图 | GES 3.0 规划"融合大模型，自动化捕捉实体关系来创建知识图谱"、"图查询中支持 LLM/GNN/DL 联合推理"（**规划阶段，未 GA**） |

---

## 3. 图数据库厂商

### 3.1 Neo4j —— 生态最完整

| 组件 | 成熟度 | 说明 |
|---|---|---|
| **`neo4j-graphrag-python`** | **官方一方库，长期支持**；但 **KG Builder 部分标注为 experimental** | 1,261 star，最后 push 2026-08-24，最新 release 1.18.0（2026-06-24）。支持 Neo4j ≥5.18.1、Aura ≥5.18.0、Neo4j 2026.01+（可用 `SEARCH` 子句做 in-index filtering）。<br>https://github.com/neo4j/neo4j-graphrag-python |
| **LLM Knowledge Graph Builder** | Neo4j Labs 项目（非 GA 产品） | 5,191 star，最后 push 2026-08-10。React + FastAPI，在线版 https://llm-graph-builder.neo4jlabs.com<br>https://github.com/neo4j-labs/llm-graph-builder |
| **Aura Agent** | **GA（2026-02-03）** | Neo4j 的托管 agentic GraphRAG 平台。$0.35/agent-hour（仅对公开 endpoint 计费，内部 agent 免费）。<br>https://neo4j.com/blog/agentic-ai/neo4j-launches-aura-agent/ · https://neo4j.com/docs/aura/aura-agent/ |

**schema 自动归纳：有，而且是默认行为。** `neo4j-graphrag-python` 从 1.8.0 起提供三档 schema 模式（文档 `user_guide_kg_builder.html`）：
- `schema="EXTRACTED"`（**或 `schema=None`，即默认值**）— 用 LLM 从输入文本自动抽取一次 schema，然后用这份 guiding schema 约束所有 chunk 的抽取，保证全语料 schema 一致
- `schema="FREE"` — 不做 schema 抽取，无约束抽取
- 手工 `GraphSchema` — 完全指定

底层组件是 `SchemaFromTextExtractor`，官方描述："analyzes the text and identifies node types, relationship types, their property types, and the patterns connecting them. It creates a complete `GraphSchema` object"。**这在功能定位上与 MemGraphRAG 的"自动归纳 type-level 本体"高度重合。**

**冲突消解：无。** Neo4j 提供的是 **Entity Resolver**（默认每次运行后执行，合并同 label + 同 name 的节点），有三种实现：`SinglePropertyExactMatchResolver`（精确匹配）、`SpaCySemanticMatchResolver`（spaCy 嵌入 + 余弦相似度）、`FuzzyMatchResolver`（RapidFuzz / Levenshtein）。**这是实体去重，不是事实冲突消解。**

**Aura Agent 的检索机制**（三类图检索工具）：Similarity Search（向量）、Parameterized Query Templates（预置图模式）、Text-to-Query Generation（动态生成 Cypher）。加上 ontology-driven agent construction——从图 schema + use case 描述自动生成 agent、工具和 prompt。ReAct loop 做多跳推理，chain-of-thought 可解释，一键部署到 REST 或 MCP endpoint。

### 3.2 FalkorDB —— 本体能力最强的开源 SDK

| 项 | 内容 |
|---|---|
| 开源/商业 | 数据库开源（5,641 star）；GraphRAG-SDK 开源（991 star，v1.4.0 / 2026-08-10）；**GraphRAG Server 是托管 SaaS** |
| 成熟度 | 活跃，SDK 迭代频繁（v1.2 → v1.3 → v1.4 在 2026-06 至 08 三个月内） |
| 核心机制 | 9 步 ingestion pipeline：Load → Chunk → Lexical Graph → Extract → Prune → Resolve → Write → Mentions → Index Chunks。图与向量同引擎（GraphBLAS 稀疏邻接矩阵）；LiteLLM 路由；dual-LLM（构图用强模型，问答用快模型） |
| 链接 | https://docs.falkordb.com/genai-tools/graphrag-sdk.html · https://docs.falkordb.com/genai-tools/graphrag-server.html · https://graphrag.falkordb.com/ |

**schema 自动归纳：有，而且是四家里做得最系统的。**
- `Ontology.from_sources(sources, llm, method=..., boundaries=..., existing=..., catalog=...)` — 从语料自动起草本体。两种模式：`method="llm"`（默认，从采样 chunk 用 LLM 推导 entities / relations / attributes）和 `method="grounded"`（把发现的类型锚定到外部词表目录——Schema.org 类型、DBpedia 实体链接，通过 DBpedia SPARQL endpoint 解析）
- `GraphRAG.suggest_schema_extensions(sources, ...)` — 扫描新语料，对照已提交的本体返回**增量** `SchemaExtensionProposal`（只提议不改动）
- **Ontology Evolution API**（15 个公开方法）— 在已填充数据的图上安全演进 schema，分三组：纯声明（无 LLM）、机械数据迁移（Cypher，无 LLM）、原子属性演进（LLM，强制不变量）

**冲突消解：只有 schema 级的，没有事实级的。** `OntologyStore.register()` 强制严格 ingest 语义：新 label 接受；已有 label 的重复声明必须是持久化定义的严格子集；试图给已有 label 加属性/模式抛 `OntologyModificationNotAllowedError`；**类型矛盾抛 `OntologyContradictionError`**。这是"本体声明层面的类型冲突"，不是"两条事实互相矛盾"。

**增量更新：有，做得很细。** `update()` / `delete_document()` / `apply_changes()`（CI 友好的批量封装，把 added 路由到 `ingest()`、modified 路由到 `update()`）。还有 chunk 级抽取缓存（`cache_unchanged_chunks`）——重新 ingest 时未变的 chunk 不重复调 LLM。有 `DocumentNotFoundError` 和 `if_missing="ingest"` 语义，以及 `update()` 被瞬时故障中断后的恢复保证。

**GraphRAG Server（托管 SaaS）**：Google 账号登录 → 上传 PDF/TXT/Markdown → 自动建图（实时进度）→ 自然语言提问（带引用 + explainability 子图）→ 交互式图可视化 → **可发布为可嵌入的 chat widget** 放到自己网站。

### 3.3 其他图数据库厂商

| 厂商 | 成熟度 | 核心机制 | schema 归纳 | 冲突消解 | 链接 |
|---|---|---|---|---|---|
| **Memgraph** | 活跃（4,357 star，2026-08-25 push） | "Atomic GraphRAG"——把 search / expansion / ranking / prompt assembly 全部表达为**单条 Cypher 查询**，一次原子操作完成；Agentic GraphRAG 让 agent 按 query 选策略；内存态，亚毫秒遍历；有 MCP Server;有 GraphRAG JumpStart 付费工程服务 | 未找到证据（**未核实**） | 未找到证据 | https://memgraph.com/graphrag |
| **TigerGraph** | 商业平台；`tigergraph/graphrag` 开源仓库很小（19 star，2026-08-20 push） | 原生图 + 向量混合检索，MCP 连接，九个预置 Solution Kit（反欺诈/AML/客户 360/供应链/网络安全） | 未找到证据（**未核实**） | 未找到证据 | https://www.tigergraph.com/graphrag/ |
| **ArangoDB** | Agentic AI Suite 的组件，文档完整 | Importer service（LLM 抽实体关系建 KG）+ Retriever service（多种检索方法，global / local graph search + 多步 research）。支持 Triton Inference Server 全本地部署（air-gapped） | 未找到证据（**未核实**） | 未找到证据 | https://docs.arango.ai/agentic-ai-suite/graphrag/technical-overview/ |
| **NebulaGraph** | "Fusion GraphRAG"，营销材料充分但技术细节公开有限 | 自称"业界首个基于原生图的 RAG 全链路增强"，融合 KG + 文档结构 + 语义映射；自称效率提升 5–10 倍 | 未核实 | 未核实 | https://nebula-graph.io/posts/how-nebulagraph-fusion-graphrag-bridges-the-gap-between-llms-and-enterprise-ai<br>主仓库 12,362 star，最后 push 2026-05-18 |
| **Kuzu** | **已终止**。仓库 2025-10-10 归档，最终版本 0.11.3 | — | — | — | **Apple 于 2025-10-09 签约收购 Kùzu Inc.**（2026-02 通过 EU DMA 备案曝光）。MIT 协议，社区已 fork（LadybugDB 等）。**不要在新项目中选用。**<br>https://github.com/kuzudb/kuzu |

---

## 4. 应用框架 / 开源工程栈

### 4.1 LlamaIndex PropertyGraphIndex

| 项 | 内容 |
|---|---|
| 成熟度 | 稳定，主线功能（llama_index 51,852 star，2026-08-24 push；`llama-index-core` v0.14.24+） |
| 核心机制 | 可组合的 `kg_extractors` 列表。默认 `SimpleLLMPathExtractor` + `ImplicitPathExtractor`；`SchemaLLMPathExtractor` 用 Pydantic + structured output 做严格 schema 约束抽取（`strict=True/False`）；也支持完全自由抽取。图存储后端：SimplePropertyGraphStore / Neo4j / Nebula / TiDB / FalkorDB |
| 链接 | https://developers.llamaindex.ai/python/framework/module_guides/indexing/lpg_index_guide/ |
| **schema 归纳** | **半自动**。`SchemaLLMPathExtractor` 需要你**手工提供** `possible_entities` / `possible_relations` / `kg_validation_schema`；也可以走 free-form 让 LLM 自由推断，但推断结果不会沉淀为一份可复用的 type-level schema 用于后续检索。**与 MemGraphRAG 的"自动归纳并用于检索"不同** |
| 冲突消解 | **无** |
| 已知坑 | 用 OpenAI structured output 时需设 `allow_additional_properties=False`（否则 JSON schema 生成 `additionalProperties: true` 导致静默失败）；新版加了 `raise_on_error` 参数（PR #22195）避免抽取失败被吞掉 |

### 4.2 LangChain / LangGraph

| 项 | 内容 |
|---|---|
| 成熟度 | **`langchain-experimental` 已于 2026-05-22 正式 sunset**（issue #87，"This sunset will take effect immediately"，最后一次发版是 2025-12） |
| 迁移路径 | `LLMGraphTransformer` 已迁至 **`langchain-neo4j`** 包。Neo4j 官方在自己的 llm-graph-builder 里也做了这次迁移（issue #1571，2026-06-17 改为 `from langchain_neo4j import LLMGraphTransformer`） |
| 核心机制 | `LLMGraphTransformer(llm, allowed_nodes=[], allowed_relationships=[], strict_mode=True, node_properties=..., relationship_properties=...)` |
| 链接 | https://reference.langchain.com/python/langchain-neo4j/graph_transformers/llm/LLMGraphTransformer |
| schema 归纳 | **无**。`allowed_nodes` / `allowed_relationships` 需手工给定；不给则完全自由抽取 |
| 冲突消解 | **无** |

**风险提示**：如果你的技术方案依赖 `langchain_experimental.graph_transformers`，需要立即迁移。该包不支持 `langchain-core>=1.0`。

### 4.3 RAGFlow（InfiniFlow）

| 项 | 内容 |
|---|---|
| 成熟度 | **最活跃的开源 RAG 平台之一**：89,173 star，2026-08-25 push |
| 核心机制 | v0.16.0 起支持在 dataset 级别构建统一知识图谱（跨多文件）。构图方法二选一：**General**（用 Microsoft GraphRAG 的 prompt）/ **Light**（**默认**，用 LightRAG 的 prompt，"consumes fewer tokens, less memory, and fewer computational resources"）。图谱 chunk 存 Elasticsearch 或 Infinity |
| 链接 | https://ragflow.io/docs/construct_knowledge_graph |
| schema 归纳 | **无，但需手工指定 Entity Types（必填）**。默认 `organization` / `person` / `event` / `category`，用户按语料自定义 |
| **冲突消解** | **无，但有 Entity Resolution（实体去重）**——可选开关，默认关闭，开启后 LLM 会合并相似实体（"2025" 与 "the year of 2025"、"IT" 与 "Information Technology"）。源码 `rag/graphrag/entity_resolution.py`：按 `entity_type` 分桶，桶内做两两组合的相似性判断，只对涉及 `subgraph_nodes` 的对做 LLM 判定。**开启会显著增加 token 消耗** |
| 增量更新 | **部分**。官方文档："When a newly uploaded file starts parsing, the generated graph will automatically update"；但改配置后"The knowledge graph does not update until you regenerate a knowledge graph for your dataset" |
| 2026 年改进 | 长时 resolution 任务的并发管理改进、崩溃后从 checkpoint 恢复、新增 spaCy NER 抽取方法 |

**RAGFlow 默认用 LightRAG 而非 Microsoft GraphRAG 的 prompt，这是"社区转向轻量方案"最直接的产品级证据。**

### 4.4 其余框架

| 项目 | star / 最后 push | 成熟度 | 图能力 | schema 归纳 | 冲突消解 |
|---|---|---|---|---|---|
| **Dify** | 153,396 / 2026-08-25 | 极活跃 | **没有原生 GraphRAG**。通过 External Knowledge Base 或 Custom Tool 接外部图服务（官方博客举例接 InfraNodus；社区有 Dify-GraphRag 用 FastAPI 包 microsoft/graphrag 暴露 `/search/global|local|drift|basic`） | 无 | 无 |
| **Cognee** | 30,238 / v1.5.3（2026-08-23） | 活跃 | `cognify()` 建记忆图；支持 OWL 本体 grounding（`RDFLibOntologyResolver`）、RDF/SPARQL 导出、RDF 摄入 | **消费本体，不归纳本体**。官方文档明确："Cognee does not provide ontology-authoring features. If you need to create, edit, or validate an ontology, use dedicated RDF/OWL tooling such as Protégé" | **明确没有。** 官方文档："There is **no explicit conflict-resolution step**: RDFLib performs an additive merge of triples"。issue #1831 的官方回复承认实体属性冲突用 **first-write-wins**（"cognify doesn't handle updating of existing values itself"）。issue #3394 把"RECONCILE / supersede（矛盾消解）"列为 **hackathon 待做项**，描述为"**Missing today**" |
| **R2R（SciPhi）** | 7,973 / **2025-11-07 最后 push，最新 release v3.6.5（2025-06-06）** | **基本停滞** | 自动实体关系抽取、community building、GraphRAG | 无 | 无 |
| **Morphik** | 3,708 / 2026-07-23 | 开源引擎仍在维护，**但公司已转型**：README 现在写"Morphik builds AI workers that run back-office operations — AP, billing, collections, and payroll — for skilled nursing and senior living operators. Morphik Core is the open-source multimodal retrieval engine behind it" | 主打 ColPali 多模态视觉检索；有 `query_with_graph` + `hop_depth` | 无 | 无 |
| **Haystack（deepset）** | 26,307 / 2026-08-24 | 活跃 | 通过集成（如 FalkorDB）支持图检索，非核心内置 GraphRAG | 无 | 无 |
| **txtai** | 12,904 / 2026-08-25 | 活跃 | 内置 graph 组件，语义图 | 无 | 无 |

### 4.5 轻量开源 GraphRAG 实现的当前活跃度

| 项目 | star | 最后 push / release | 判断 |
|---|---|---|---|
| **HKUDS/LightRAG** | **39,147** | 2026-08-24 / v1.5.7rc2（2026-08-19） | **最活跃，且 star 数已超过 Microsoft GraphRAG（35,662）**。EMNLP 2025 论文，MIT 协议 |
| gusye1234/nano-graphrag | 3,973 | 2026-01-27 | **停滞**（7 个月无提交），84 个未关 issue |
| circlemind-ai/fast-graphrag | 3,848 | 2025-11-01 | **停滞**（近 10 个月无提交） |

**LightRAG 详解**

| 项 | 内容 |
|---|---|
| 核心机制 | 双层架构同时管理 KG 与向量嵌入；dual-level retrieval |
| **增量更新** | **这是它的核心卖点。** 官方 README："New data only needs to go through a standard graph indexing pipeline to generate a local graph, which is then directly integrated into the existing graph via **set merging**. This process eliminates the need to disrupt the original structure or rebuild the global index"。删除文档时利用构建期的 LLM 缓存快速重建受影响的实体关系 |
| 生产部署 | **默认存储是文件持久化的内存数据库，官方明确说"not suitable for production"**。生产需换 PostgreSQL / MongoDB / OpenSearch（单后端覆盖全部四类存储），或 Milvus/Qdrant（向量）+ Neo4j/Memgraph（图）。v1.5.6 引入 `PGTableGraphStorage`（原生 PG 表，去掉 Apache AGE 依赖），使 PostgreSQL 成为推荐的 all-in-one 后端 |
| schema 归纳 | **无** |
| 冲突消解 | **无** |
| 商业支持 | **无 SLA**。定位是 research-grade 库，生产团队自托管 |

---

## 5. 垂直 / 商业产品

| 产品 | 厂商 | 开源/商业 | 成熟度 | 核心机制 | schema 归纳 | 冲突消解 | 链接 |
|---|---|---|---|---|---|---|---|
| **Zep / Graphiti** | Zep AI | Graphiti 开源（30,268 star，v0.29.3 / 2026-07-27）；Zep 商业 SaaS | **两者都活跃** | **双时态（bi-temporal）知识图谱**，专为 agent memory 设计。Graphiti 可跑在 Neo4j / FalkorDB 上；Zep 提供 Context Graph Engine（自称 sub-200ms p95） | 无（用固定/自定义 entity types） | **有，且是全场唯一在生产产品中做到的。** 见下方详解 | https://github.com/getzep/graphiti · https://www.getzep.com/ai-agents/temporal-knowledge-graph/ |
| **Writer Knowledge Graph** | Writer | 商业，闭源 | 企业级产品，客户含 Accenture / Qualcomm / Vizient | 专门训练的 LLM 建语义关系；retrieval-aware compression 压缩并加 metadata 索引；Palmyra LLM 生成。自称 RobustQA 86.31%（对比的 7 个 vector RAG 方案得分 32.74–75.89），平均响应 <0.6s，成本比 DIY vector RAG 低 67% | 未核实 | 未核实 | https://writer.com/product/graph-based-rag/ · https://writer.com/engineering/rag-benchmark/ |
| **Glean** | Glean | 商业，闭源 | 企业级 GA | Enterprise Graph：content + people + activity 三支柱，100+ connector，**权限感知（permission-aware）到 fact 级**。混合检索：向量 + 经典 IR 信号（词频/时效/权威度/互动）+ 图结构（所有权/组织邻近度/链接结构）。有 personal graph | 无（图是从企业系统的结构化关系构建，不是从文本归纳本体） | 未核实 | https://docs.glean.com/security/knowledge-graph |
| **Stardog Voicebox** | Stardog | 商业 | **GA（2024-04 起）**，支持 OpenAI / Anthropic 前沿模型，支持 VPC 私有部署，客户含 NASA / 美国国防部 / Raytheon | NL → SPARQL → 在 Stardog 知识图谱上执行；结合 Stardog 推理引擎（Inference Engine）和 Virtual Graphs 联邦查询；查不到就明确回答"Cannot find an answer for this question"（拒答而非幻觉）；追踪答案来源（RAG / code / 外部 LLM / 直接图查询） | **有，但方向不同**：Voicebox 的 "Knowledge Graph Data Modeling" 能从自然语言 prompt、CSV 或任意 Stardog Datasource 创建**新的知识图谱数据模型**，配合 Stardog Designer 做建模生命周期。这是**辅助人工建模**，不是从语料自动归纳本体 | 无（依赖 SPARQL/OWL 推理引擎做一致性约束，但这是逻辑约束不是 LLM 冲突消解） | https://docs.stardog.com/voicebox/ |
| **WhyHow.ai** | WhyHow.AI | 开源仓库 + 商业 | **公司已转型，不再是 GraphRAG 产品公司。** 官网（2026-01 更新）现在是"AI-powered legal intelligence for plaintiff-side litigators"——诉讼智能 / 原告获取。约 9 名员工 | 原 Knowledge Graph Studio（927 star）、Knowledge Table（672 star）等仓库仍在 GitHub 上 | — | — | https://whyhow.ai/ · https://github.com/whyhow-ai<br>**评估建议：不要把它当作可依赖的 GraphRAG 供应商** |
| **Vectara** | Vectara | 商业 SaaS | GA | **没有原生 GraphRAG**。六阶段检索管线：BM25 + dense 混合、Boomerang 多语言 embedding、Slingshot reranker、HHEM 幻觉检测（<50ms）、corpus 级 RBAC + 元数据过滤 | 无 | 无 | https://docs.vectara.com/docs/platform-architecture/knowledge |
| **Elastic / Elasticsearch** | Elastic | 商业 + 开源 | **没有 GA 的 GraphRAG 产品功能** | Elastic Labs 有官方技术博客，教你用三索引结构存三元组，在 ES 内动态构建/剪枝/线性化子图，"without requiring additional infrastructure"，不需要单独的图数据库。**这是模式文章，不是产品** | 无 | 无 | https://www.elastic.co/search-labs/blog/rag-graph-traversal |
| **Databricks** | Databricks | 商业 | **没有原生 GraphRAG 产品**，是**与 Neo4j 的合作参考架构** | Databricks 做处理与编排（Unity Catalog + Mosaic AI Agent Framework / Agent Bricks + MLflow），Neo4j Spark Connector 把 Delta Table 数据搬进 Neo4j 做图检索。官方有网络安全 SOC 的示例 repo | 无 | 无 | https://www.databricks.com/blog/building-improving-and-deploying-knowledge-graph-rag-systems-databricks · https://github.com/databricks-industry-solutions/graphrag-demo |
| **Ontotext / data.world** | — | — | **本次调研未找到 2025–2026 年针对 GraphRAG 的一手产品证据** | — | — | — | **未核实** |

### 5.1 Zep / Graphiti 的冲突消解机制（重点，唯一命中）

这是全场唯一在**生产产品**中实现了构建期知识冲突检测与消解的方案，机制细节如下（源自官方文档、DeepWiki 源码索引和 Zep 论文 arXiv:2501.13956）：

1. **新 episode 到达**，携带可能矛盾的信息
2. **LLM 在 edge resolution 阶段分析矛盾**（`graphiti_core/utils/maintenance/edge_operations.py:484`）。系统用 LLM 把新边与**语义相关的**已有边做比对来识别潜在矛盾（`prompt_library.dedupe_edges.resolve_edge()`）
3. **旧边被作废（不删除）**：
   - `invalid_at` ← 新事实的 `valid_at`
   - `expired_at` ← 当前系统时间
4. **创建新边**
5. **反向检查**：如果某个矛盾候选的 `valid_at` 比新边的 `valid_at` 更新，则**新边在摄入时就直接标为过期**（`edge_operations.py:688-703`）

关键设计选择：**temporal edge invalidation 而非 deletion**，完整保留系统"知道什么、什么时候知道的"历史。双时态模型区分 transaction time（`created_at`/`expired_at`）和 valid time（`valid_at`/`invalid_at`），支持 point-in-time 查询。

**与 MemGraphRAG 的对比**：
- **相同点**：都在构建期用 LLM 检测语义矛盾并做消解
- **不同点**：
  - Graphiti 的消解策略是**时间优先**（"Graphiti consistently prioritizes new information when determining edge invalidation"），MemGraphRAG 是**证据优先**（retrieve provenance passages from passage layer，比对文本证据后裁决）
  - Graphiti 消解的触发条件是**语义相关的边**，MemGraphRAG 额外用了 **ontology-level structural constraints**（论文式 5：`Sim(t,t') > θ ∨ Match(t,t')`）
  - Graphiti 只做作废（invalidation），MemGraphRAG 有更丰富的 corrective action：filtering invalid facts / merging redundant triples / resolving temporal or granularity inconsistencies
  - Graphiti 定位是 **agent memory**（对话流、时序事实），MemGraphRAG 定位是**语料索引**（静态文档集）

Graphiti 官方文档里的自我对比表（**厂商自述，注意立场**）：

| 系统 | Valid Time | Transaction Time | Invalidation | Point-in-Time Queries |
|---|---|---|---|---|
| Graphiti | ✅ | ✅ | ✅ Temporal | ✅ |
| GraphRAG | ❌ | ✅ | ❌ | ❌ |
| Neo4j | 🟡 Manual | ✅ | 🟡 Manual | 🟡 需自定义 schema |
| Vector DB | ❌ | ✅ | ❌ 只能删 | ❌ |

---

## 6. 重点问题回答

### 问题 1：主流选择是什么？谁 GA 了？Microsoft GraphRAG 在 2026 年的地位？

**GA / 生产可用（有 SLA 或明确商业支持）：**

| 方案 | GA 时间 | 类型 |
|---|---|---|
| Amazon Bedrock KB GraphRAG | 2025-03-07 | 全托管 |
| Neo4j Aura Agent | 2026-02-03 | 全托管 agentic GraphRAG |
| 腾讯云 ADP 知识图谱 GraphRAG | 2026-02 文档 / 2026-04 更新日志 | 云平台功能 |
| 阿里云 ADB-PG GraphRAG 服务 | 云产品功能 | 库内 SQL API |
| 百度千帆知识库知识图谱 | 云产品功能（¥0.4/标准页） | 云平台功能 |
| FalkorDB GraphRAG Server | — | 托管 SaaS |
| Writer Knowledge Graph | — | 闭源企业产品 |
| Glean | — | 闭源企业产品 |
| Stardog Voicebox | 2024-04 | 闭源企业产品 |
| Zep | — | SaaS |
| Microsoft Foundry IQ | 2026-06 | 全托管，但**是 agentic retrieval 不是 GraphRAG** |

**只是 demo / 参考架构 / 实验性：**
- Google Spanner Graph GraphRAG（reference architecture + LangChain 集成）
- Databricks（与 Neo4j 的合作 pattern + 示例 repo）
- Elastic（技术博客里的实现模式）
- Neo4j `neo4j-graphrag-python` 的 **KG Builder 部分**（官方标注 experimental，"not recommended for production use"）
- Azure-Samples/graphrag-accelerator（**已归档**）
- Microsoft Discovery Bookshelf（产品功能，但**不支持增量索引**）
- Fabric IQ Ontology（**Preview**）

**Microsoft GraphRAG 的 2026 年地位：**

1. **仍是概念标杆，不再是工程首选。** README 自认维护模式、不接新 PR、不做新功能、"not an officially supported Microsoft offering"。
2. **"索引成本太高"是公认批评，有具体数字支撑。** 公开讨论中的典型数据点：
   - 有团队 2024 年初把企业级语料索引一次花了约 **$33,000**
   - 索引消耗约为源 token 的 **5–10 倍**；LLM 实体抽取占索引 token 的约 **58%**
   - 500 页语料的对比：Vector RAG <$5 / 数分钟；LightRAG ~$0.50 / ~3 分钟；Microsoft GraphRAG **$50–200 / ~45 分钟**
   - 学术侧对照（不同论文、不同方法集，**不可直接跨表比较**）：HippoRAG2 索引约 9.2M input token vs GraphRAG 约 115.5M（arXiv:2502.14802 Table 12）；GraphRAG-Bench Novel split 上 MS-GraphRAG(global) 查询用了约 331,375 token（单 prompt 可达约 40,000）vs vanilla RAG 约 879，LightRAG 约 100,832，Fast-GraphRAG 约 4,204，HippoRAG2 约 1,008（arXiv:2506.05690 §4.4）
   - **需要注意**：这两组数字来自两篇不同的论文、不同方法集，没有单一 primary source 把 index-build 成本和 query-token 成本放在同一坐标系里
3. **社区确实转向了轻量方案，有硬证据：**
   - LightRAG star 数（39,147）**已超过** Microsoft GraphRAG（35,662）
   - **RAGFlow 把 LightRAG 的 prompt 设为默认**构图方法，Microsoft GraphRAG 是可选项
   - Microsoft 自己也承认原架构低效，做了 Dynamic Community Selection（2025-01，官方称 token 用量降 79%）和 LazyGraphRAG（索引成本降至 0.1%）
4. **但"转向轻量"不等于"转向 LightRAG"**。更准确的说法是市场分成了三块：① 云厂商托管方案（Bedrock/Neo4j Aura/腾讯 ADP）；② 图数据库厂商 SDK（Neo4j/FalkorDB）；③ 轻量自建（LightRAG）。而 Microsoft 自己的产品化方向已经完全转向 **agentic retrieval**（Foundry IQ），这是比"graph vs vector"更大的架构转向。

### 问题 2：有没有做到 MemGraphRAG 的两件事？

#### (a) 自动归纳 type-level 本体/schema 并用于检索 —— **有，多家做到了**

| 方案 | 是否自动归纳 | 证据 | 是否用于检索 |
|---|---|---|---|
| **Neo4j `neo4j-graphrag-python`** | ✅ **是，且是默认行为** | `schema="EXTRACTED"` 或 `schema=None`（默认）用 LLM 从文本自动抽 schema；`SchemaFromTextExtractor` 产出完整 `GraphSchema`（node types / relationship types / property types / connecting patterns）。1.8.0 起提供 | ✅ 作为 guiding schema 约束所有 chunk 的抽取，保证全语料一致 |
| **FalkorDB GraphRAG-SDK** | ✅ **是，且最系统** | `Ontology.from_sources(method="llm" \| "grounded")`；`suggest_schema_extensions()` 提议增量扩展；15 个方法的 Ontology Evolution API | ✅ schema-guided extraction + 持久化本体图 |
| **腾讯 Youtu-GraphRAG** | ✅ 是（需 seed schema，支持自动扩展） | 论文的 schema-guided agent；ablation 显示去掉 schema 在 AnonyRAG-CHS 上掉 7.27% | ✅ **agentic retriever 直接读 schema** 把复杂 query 拆成原子子查询——这是与 MemGraphRAG 最像的设计 |
| **Stardog Voicebox** | 🟡 半自动 | 从 NL prompt / CSV / Datasource 创建 KG 数据模型，配合 Designer 做建模生命周期 | ✅ 但走的是 SPARQL 路线 |
| **Microsoft Fabric IQ Ontology** | 🟡 半自动（**Preview**） | 可从 Power BI semantic model 自动生成 ontology bootstrap | ✅ NL2Ontology 查询层 |
| LlamaIndex `SchemaLLMPathExtractor` | ❌ 需手工给 schema | `possible_entities` / `possible_relations` / `kg_validation_schema` 都是必填参数 | ✅ 但 schema 是人给的 |
| LangChain `LLMGraphTransformer` | ❌ 需手工给 | `allowed_nodes` / `allowed_relationships` | — |
| RAGFlow | ❌ 需手工给 Entity Types（必填） | 默认 organization/person/event/category | — |
| Microsoft GraphRAG | ❌ | 有 `prompt-tune` 自动生成抽取 prompt，但不产出可检索的 schema 层 | — |
| Bedrock / Spanner / Cognee / LightRAG | ❌ | Cognee 官方明说不提供本体创作功能 | — |

**结论：schema 自动归纳不是 MemGraphRAG 的差异化优势。** Neo4j 已经把它做成默认行为，FalkorDB 做得比 MemGraphRAG 更工程化（有本体演进 API、有外部词表 grounding、有增量 schema 提议），腾讯 Youtu-GraphRAG 在"schema 贯通构图与检索"这个具体设计上与 MemGraphRAG 几乎同构且已上云。

#### (b) 构建期知识冲突检测与消解 —— **几乎没有，这是真正的空白**

| 方案 | 有无 | 证据 |
|---|---|---|
| **Zep / Graphiti** | ✅ **有**（唯一的生产级实现） | LLM 检测矛盾 → 双时态边作废（`invalid_at` / `expired_at`），保留历史。见 §5.1 |
| FalkorDB | 🟡 **只有 schema 级** | `OntologyContradictionError`——本体注册时的类型矛盾。**不是事实级冲突** |
| Neo4j | ❌ 只有 entity resolution | 三种 resolver 合并同一实体（精确/spaCy 语义/RapidFuzz 模糊）。**去重 ≠ 冲突消解** |
| RAGFlow | ❌ 只有 entity resolution | `rag/graphrag/entity_resolution.py`，LLM 合并"IT"和"Information Technology" |
| **Cognee** | ❌ **官方明确承认没有** | 文档："There is **no explicit conflict-resolution step**"；issue #1831 官方回复：实体属性冲突是 **first-write-wins**；issue #3394 把 RECONCILE/supersede 列为 hackathon 任务，标注"**Missing today**" |
| Microsoft GraphRAG / Bedrock / Spanner / 阿里云 / 百度 / 腾讯 / KAG / LightRAG / LlamaIndex / LangChain | ❌ | 均未在文档中提及构建期冲突检测消解 |
| Writer / Glean / TigerGraph / ArangoDB / Memgraph / NebulaGraph / 华为 | **未核实** | 未找到一手证据说明有或没有 |

**结论：这是 MemGraphRAG 唯一站得住的差异化点。** 但需要注意两点：

1. **学术界已经有多篇同期工作在做这件事**，MemGraphRAG 不是孤例：ConflictRAG（arXiv:2605.17301，检测-消解统一管线，分 factual/temporal/opinion 三类冲突用不同策略，factual 用 Entropy-TOPSIS 做多准则源选择）、ArbGraph（arXiv:2604.18362，arbitrate-first generate-later，把 claim 组织成含支持/矛盾关系的 Evidence Graph 后迭代可信度仲裁）。这说明"冲突消解"是 2026 年的学术热点，不是独有洞察。
2. **有商业公司在把它产品化**：TypeGraph 的公开技术博客描述了一套完整的矛盾检测系统——每条三元组带 provenance（document ID / extraction date / publication date / source authority score），按 subject-predicate 对齐后检测冲突，支持 batch 扫描 + query-time 检测双路径，配 W3C PROV 兼容的审计日志。**（注：这是厂商自述，未独立验证其规模化效果。）**

**给评估的建议**：如果 MemGraphRAG 要主张工业价值，"冲突消解"这条线需要回答三个工业界会问的问题——
- **可审计性**：消解决策能否追溯？为什么选了 A 不选 B？（Graphiti 保留完整历史，TypeGraph 有 PROV 日志，MemGraphRAG 目前只保留最终 memory.json）
- **可配置性**：能否让用户配置消解策略（recency / authority / 人工介入）？（Cognee 的 hackathon 提案里已经在设计 `confidence_threshold` / `prefer` / `dry_run` 三个配置项）
- **成本**：异步扫描已有事实的复杂度在百万级三元组上是什么量级？

### 问题 3：成本与工程现实

**公开的索引 token 成本数据**（已在问题 1 中列出）核心结论：
- Microsoft GraphRAG 的索引成本约为源 token 的 5–10 倍，其中约 58% 花在 LLM 实体抽取
- 三个数量级的差距：full GraphRAG → LazyGraphRAG 索引成本降至约 0.1%
- 真实价格锚点：百度千帆 ¥0.4/标准页（含知识图谱构建的高级解析）；AWS Neptune Analytics 约 $0.48/小时（AWS 示例配置）；Neo4j Aura Agent $0.35/agent-hour

**增量更新支持情况：**

| 方案 | 增量更新 | 具体机制 |
|---|---|---|
| **LightRAG** | ✅ **最强** | set merging 直接并入现有图，不重建全局索引；删除时用构建期 LLM 缓存快速重建受影响实体关系。第三方引用称更新处理时间比 rebuild-on-add 减少约 70%（**未独立验证**） |
| **FalkorDB GraphRAG-SDK** | ✅ **最工程化** | `update()` / `delete_document()` / `apply_changes()`；chunk 级抽取缓存（`cache_unchanged_chunks`）跳过未变 chunk 的 LLM 调用；中断恢复保证 |
| **Amazon Bedrock KB** | ✅ | `start-ingestion-job` 增量 sync + direct ingestion（`KnowledgeBaseDocuments` API 直接增删改单文档） |
| **Microsoft GraphRAG** | ✅ | `graphrag update` CLI 命令，写到 `update_output` 目录 |
| **RAGFlow** | 🟡 部分 | 新上传文件解析时图自动更新；但改配置后需手动 regenerate |
| **Neo4j** | 🟡 | 库本身支持实时写入；`neo4j-graphrag-python` 的 pipeline 可重复跑，entity resolver 会合并；但没有专门的 incremental indexing 抽象 |
| **Microsoft Discovery Bookshelf** | ❌ | 官方："The product team also **plans to** support incremental indexing" |
| nano-graphrag / fast-graphrag | 项目已停滞，不建议评估 | — |

**大规模语料的可行性**——公开讨论的一致结论：
- **先看查询分布再决定**。多个来源（含 Neo4j / Glean / Pinecone / Writer / Vectara 在 2026 年 3–5 月各自发布的对比文章）殊途同归地指向：**hybrid 是 2026 年的 baseline**。vector 赢在模糊相似和单跳，graph 赢在多跳推理、实体消歧、权限和溯源
- **典型建议阈值**：语料实体数 <1,000 且关系简单时，用带良好治理的元数据过滤的 vector index 就能以约 1/10 成本跑赢 GraphRAG
- **失败模式**："GraphRAG pilots succeed. GraphRAG production deployments often fail quietly"——不是检索质量立刻下降，而是**图维护开销被低估**。生产化的关键是把图当成长期数据产品（schema 治理、freshness SLA、entity resolution），而不是一次性构建
- **成本结构在反转**：随着 LazyGraphRAG 类方案和模型价格下降，"索引成本"作为反对理由的分量在下降，剩下的主要成本变成了**治理成本**（跨部门统一"customer"的定义、schema 变更的向后兼容性测试、本体约束的合规验证）——这部分仍然昂贵且需要人

### 问题 4：有没有专门的 GraphRAG 托管服务 / SaaS？

**有，但数量不多，且大多是"图数据库厂商 + agent 平台"的形态，而非纯粹的 GraphRAG SaaS：**

| 服务 | 形态 | 定价 | 链接 |
|---|---|---|---|
| **Amazon Bedrock KB GraphRAG** | 全托管，几次点击开启，无需图建模知识 | Neptune Analytics 按预置内存 + Bedrock 调用费 | https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-build-graphs-build.html |
| **Neo4j Aura Agent** | 全托管 agentic GraphRAG，一键部署到 REST / MCP endpoint | **$0.35/agent-hour**（仅公开 endpoint 计费，内部 agent 免费）；Free / Professional / Business Critical 三档 Aura 都可用 | https://neo4j.com/product/aura-agent/ |
| **FalkorDB GraphRAG Server** | **最接近"纯 GraphRAG SaaS"**：Google 登录 → 传文档 → 自动建图 → NL 问答（带引用 + explainability 子图）→ 可发布为嵌入式 chat widget | 未在文档中公开 | https://graphrag.falkordb.com/ |
| **腾讯云 ADP GraphRAG** | 云平台知识库功能，可视化图谱管理 | 随 ADP 计费 | https://cloud.tencent.com/document/product/1759/128202 |
| **阿里云 ADB-PG GraphRAG** | 数据库内置服务，SQL API | 随 ADB-PG 实例计费 | https://help.aliyun.com/zh/analyticdb/analyticdb-for-postgresql/user-guide/use-the-graphrag-service |
| **百度千帆知识库** | 云平台功能 | **¥0.4/标准页**（高级解析，含图谱构建），免费 100 页 | https://cloud.baidu.com/doc/qianfan/s/Zmlj32okw |
| **Zep** | agent memory SaaS（Context Lake / Context Graph Engine） | 未在本次调研中核实 | https://www.getzep.com/ |
| **Writer / Glean / Stardog Voicebox** | 企业级闭源平台，GraphRAG 是其中一层能力 | 企业销售 | 见 §5 |

**明确不是 GraphRAG SaaS 的**：Microsoft Foundry IQ（是 agentic retrieval，GA 2026-06）、Vectara（无图能力）、Azure AI Search（是 GraphRAG 的向量后端，不是 GraphRAG 服务）。

---

## 7. 2026 年产品格局判断

### 7.1 四层市场结构

```
第 1 层｜托管 GraphRAG 服务（最少工程量，最少可控性）
  AWS Bedrock KB GraphRAG · Neo4j Aura Agent · FalkorDB GraphRAG Server
  腾讯云 ADP · 阿里云 ADB-PG · 百度千帆

第 2 层｜企业级闭源平台（GraphRAG 是其中一层能力）
  Writer Knowledge Graph · Glean · Stardog Voicebox · Zep

第 3 层｜图数据库厂商 SDK（自建，可控性高）
  neo4j-graphrag-python · FalkorDB GraphRAG-SDK · ArangoDB Agentic AI Suite
  Memgraph · TigerGraph · NebulaGraph

第 4 层｜开源框架与轻量实现（完全自建）
  LightRAG（最活跃）· RAGFlow（默认用 LightRAG prompt）· Cognee · Graphiti
  LlamaIndex PropertyGraphIndex · Microsoft GraphRAG（维护模式）
  ✝ nano-graphrag / fast-graphrag / R2R（已停滞）
```

### 7.2 五个关键判断

1. **"GraphRAG vs Vector RAG"的辩论已经结束，答案是 hybrid。** 2026 年 3–5 月，Microsoft、Neo4j、Glean、Pinecone、Squirro、Writer、Vectara 各自独立发布了同一个结论。有价值的问题已经不是"选哪个"，而是"怎么组合、在什么数据量上、以及语料本身质量如何"。

2. **微软的战略重心已经从 GraphRAG 转向 agentic retrieval。** Foundry IQ（GA 2026-06）是多源 agentic retrieval，不是 graph-based RAG。GraphRAG 库进维护模式，accelerator 归档。这个信号的分量比社区 star 数更重——它说明大厂判断"更强的模型 + 更好的 query planning"比"更重的离线索引"性价比更高。同一时期还有一个更极端的数据点：Claude Code 团队公开说他们早期用 RAG + 向量库，但发现 **agentic search（grep/glob）效果更好**，最终既不用向量库也不用 graph RAG。

3. **索引成本的批评是真实的，但正在失效。** $33,000 → LazyGraphRAG 的 0.1%，加上模型价格持续下降，"太贵了"已经不再是主要反对理由。**新的瓶颈是治理成本和维护开销**——schema 演进、entity resolution 质量、freshness SLA、跨部门的语义对齐。这也解释了为什么 FalkorDB 在 2026 年把大量精力投在 Ontology Evolution API（15 个方法，分三组按是否调 LLM 分层）上，而不是投在检索算法上。

4. **中国厂商的图谱能力普遍是"知识库的一个可选开关"，而非独立产品。** 阿里（ADB-PG 插件）、百度（高级解析的一项）、华为（知识库 RAG 类型二选一）都是这个模式。唯一的例外是**腾讯**：Youtu-GraphRAG 有 ICLR 2026 论文 + 开源仓库 + 云上企业版三件套，是最完整的一条链路。而蚂蚁 KAG/OpenSPG 技术最深，但**开源活跃度在 2026 年明显下降**（KAG 最后 release 是 2025-06，OpenSPG 引擎超过一年没更新）。

5. **图数据库行业本身在洗牌。** Kuzu 被 Apple 收购后归档（2025-10），社区靠 fork 续命。这提醒一件事：**选 GraphRAG 底座时，数据库供应商的商业可持续性和退出路径是一个真实风险项**，尤其对使用嵌入式或小众图库的方案。

### 7.3 给企业选型的实用建议

| 场景 | 建议 |
|---|---|
| 已在 AWS，想最快见效 | Bedrock KB GraphRAG（几次点击，GA，有增量），但接受"无 schema 归纳、无冲突消解、只支持 S3"的限制 |
| 已有 Neo4j，需要可解释的 agentic 检索 | Aura Agent（GA，$0.35/agent-hour，ontology-driven 自动生成 agent） |
| 需要最强的本体管理与演进能力 | FalkorDB GraphRAG-SDK（Ontology Discovery + Evolution + 增量更新最完整） |
| 语料频繁变动，预算敏感，愿意自己运维 | LightRAG + PostgreSQL（v1.5.6 的 `PGTableGraphStorage` 让单库覆盖四类存储），但**默认存储不能上生产**，且无 SLA |
| 需要处理时序矛盾（事实会变的场景） | Zep / Graphiti（唯一有生产级冲突消解的方案） |
| 想要开箱即用的完整 RAG 平台 | RAGFlow（89k star，默认 Light 方法，有 entity resolution 开关） |
| 中国境内部署 | 腾讯云 ADP（最完整）> 阿里云 ADB-PG（SQL 原生）> 百度千帆（定价最透明） |
| **不建议新项目采用** | Kuzu（已归档）· WhyHow.ai（已转型）· nano-graphrag / fast-graphrag / R2R（已停滞）· Azure-Samples/graphrag-accelerator（已归档）· `langchain_experimental.graph_transformers`（已 sunset，迁 `langchain-neo4j`） |

---

## 8. 学术原型 vs 工业产品的差距在哪

以 MemGraphRAG 为例，把差距拆成六个具体维度：

### 8.1 存储与运行时

| 维度 | MemGraphRAG（研究原型） | 工业产品的最低要求 |
|---|---|---|
| 存储 | 本地 JSON（`memory.json`、`openie_results_ner_*.json`）+ igraph + GraphML | 事务型/分布式图库（Neo4j / Neptune / FalkorDB / Spanner / ADB-PG），ACID、备份、多租户、RBAC |
| 向量 | 本地目录下的 embedding store | 与图同引擎（FalkorDB / Memgraph / Spanner）或托管向量库，支持过滤和权限 |
| 并发 | 单进程脚本 | 并发写入、崩溃恢复、checkpoint 续跑（RAGFlow 和 FalkorDB 都专门做了这块） |
| 接口 | CLI（`python code/index.py` / `retrieval_dataset_test.py`） | REST / MCP / SDK；Neo4j Aura Agent 和 Foundry IQ 都以 MCP server 为一等公民 |

### 8.2 增量更新——最大的工程鸿沟

MemGraphRAG 目前是 `--force-index-from-scratch` 的全量重建模式。工业界这一块已经卷到很细的粒度：

- **FalkorDB**：chunk 级抽取缓存，未变的 chunk 完全跳过 LLM 调用；`update()` 中断后可恢复；`apply_changes()` 把 added/modified/deleted 分别路由到不同 primitive
- **LightRAG**：set merging 并图，删除文档时用构建期 LLM 缓存快速重建受影响子图
- **Bedrock**：direct ingestion API，单文档增删改无需整体 sync

**对 MemGraphRAG 的具体影响**：三层记忆 + 派生图的架构里，新增一批文档意味着 schema 层可能要重新归纳（低频模式过滤的阈值会变）、fact 层要重跑冲突检测（新事实可能与任意已有事实冲突）、派生图要重建。**这三件事都是全局操作**，如果不设计增量版本，索引成本会随语料规模超线性增长。这是从原型走向产品最硬的一道坎。

### 8.3 成本可控性

工业产品普遍提供成本旋钮，MemGraphRAG 目前只记录 token usage 而不提供控制手段：

- Microsoft GraphRAG：Dynamic Community Selection（降 79% token）
- LazyGraphRAG：relevance test budget 参数，per-query 权衡成本与深度
- KAG：轻量级构建模式（降 89% 构建 token）
- RAGFlow：Light（LightRAG prompt）vs General（GraphRAG prompt）二选一；entity resolution 作为可选开关（因为它烧 token）
- FalkorDB：dual-LLM——构图用强模型、问答用快模型，通过 LiteLLM 路由

### 8.4 评测口径

MemGraphRAG 在 HotpotQA 类基准上做评测，但工业界关心的是不同的东西：

- **知识泄漏**：腾讯 Youtu-GraphRAG 专门造了 Anonymous Reversion 任务和 AnonyRAG 数据集来消除 LLM 参数化知识对评测的干扰，并区分 open 模式（允许用参数知识）和 reject 模式（证据不足必须拒答）。**Youtu 的 ablation 显示 reject 模式的提升（7–14 点）普遍大于 open 模式（2–8 点）**，说明真实收益来自检索质量而非参数记忆——这个方法论值得 MemGraphRAG 借鉴
- **拒答能力**：Stardog Voicebox 明确"Cannot find an answer for this question"；Vectara 有 HHEM 幻觉检测（<50ms）
- **可追溯性**：inline citation 是所有企业产品的标配

### 8.5 治理与合规

这块 MemGraphRAG 完全没有涉及，但恰恰是 2026 年企业采购的决定性因素：

- **权限**：Glean 做到 fact 级 permission-aware；Foundry IQ 同步 ACL、遵守 Microsoft Purview 敏感度标签、以调用者的 Entra 身份执行查询
- **审计**：W3C PROV 兼容的审计日志（TypeGraph）、消解决策可追溯（Graphiti 保留完整历史）
- **部署形态**：VPC / on-prem / air-gapped（Stardog Karaoke 一体机、ArangoDB 的 Triton 全本地部署、Writer 的"不用你的数据训练"承诺）

### 8.6 差距总结：三个层次

**层次一（可以补，工作量明确）**：换成生产级存储后端、加 REST/MCP 接口、加增量更新。这些是纯工程活，参照 LightRAG 和 FalkorDB 的做法即可。

**层次二（需要重新设计）**：增量场景下的 schema 演进和冲突重检。MemGraphRAG 的 schema 层是"抽象 fact 层 + 过滤低频模式"得来的，语料增长时 schema 会漂移；冲突检测是"新三元组对全量 fact 层做扫描"，规模上去后不可行。这需要架构级的重新设计，可以参考 FalkorDB 的 `suggest_schema_extensions()`（只提议增量、不改动已有）和 Graphiti 的"只对语义相关的边做 LLM 判定"（用向量索引把候选集缩小）。

**层次三（学术方案的真正机会）**：**证据驱动的冲突消解 + 可审计的消解决策**。这是工业界的明确空白——Graphiti 是时间优先（新的赢），MemGraphRAG 是证据优先（回原文比对）；Cognee 是 first-write-wins 并公开承认这是缺陷。如果 MemGraphRAG 能证明"证据优先"在企业语料（政策文件、合同、技术手册这类版本会变但没有显式时间戳的场景）上显著优于"时间优先"，并且给出消解决策的审计轨迹，这条线是有产品化价值的。

**反过来说**，MemGraphRAG 的"自动归纳 type-level 本体"这一条，Neo4j 已经做成默认行为、FalkorDB 做得更完整、腾讯已经上云——**不宜作为主要卖点对外主张**。

---

## 附录 A：GitHub 活跃度实测数据（2026-08-25）

| 仓库 | Star | 最后 Push | 最新 Release | 归档 |
|---|---:|---|---|---|
| HKUDS/LightRAG | 39,147 | 2026-08-24 | v1.5.7rc2（2026-08-19） | 否 |
| microsoft/graphrag | 35,662 | 2026-08-24 | v3.1.2（2026-08-21） | 否（维护模式） |
| langgenius/dify | 153,396 | 2026-08-25 | — | 否 |
| infiniflow/ragflow | 89,173 | 2026-08-25 | — | 否 |
| run-llama/llama_index | 51,852 | 2026-08-24 | — | 否 |
| getzep/graphiti | 30,268 | 2026-08-21 | v0.29.3（2026-07-27） | 否 |
| topoteretes/cognee | 30,238 | 2026-08-24 | v1.5.3（2026-08-23） | 否 |
| deepset-ai/haystack | 26,307 | 2026-08-24 | — | 否 |
| arangodb/arangodb | 14,262 | 2026-08-25 | — | 否 |
| neuml/txtai | 12,904 | 2026-08-25 | — | 否 |
| vesoft-inc/nebula | 12,362 | 2026-05-18 | — | 否 |
| OpenSPG/KAG | 9,012 | **2026-01-28** | **v0.8.0（2025-06-27）** | 否（放缓） |
| SciPhi-AI/R2R | 7,973 | **2025-11-07** | **v3.6.5（2025-06-06）** | 否（停滞） |
| FalkorDB/FalkorDB | 5,641 | 2026-08-24 | — | 否 |
| neo4j-labs/llm-graph-builder | 5,191 | 2026-08-10 | — | 否 |
| memgraph/memgraph | 4,357 | 2026-08-25 | — | 否 |
| kuzudb/kuzu | 4,026 | **2025-10-10** | 0.11.3 | **是** |
| gusye1234/nano-graphrag | 3,973 | **2026-01-27** | — | 否（停滞） |
| circlemind-ai/fast-graphrag | 3,848 | **2025-11-01** | — | 否（停滞） |
| morphik-org/morphik-core | 3,708 | 2026-07-23 | — | 否（公司转型） |
| Azure-Samples/graphrag-accelerator | 2,409 | **2025-05-27** | — | **是** |
| OpenSPG/openspg | 2,212 | **2025-07-05** | — | 否（停滞） |
| neo4j/neo4j-graphrag-python | 1,261 | 2026-08-24 | 1.18.0（2026-06-24） | 否 |
| TencentCloudADP/youtu-graphrag | 1,250 | **2026-02-26** | — | 否（放缓，但有云上企业版） |
| FalkorDB/GraphRAG-SDK | 991 | 2026-08-24 | v1.4.0（2026-08-10） | 否 |
| whyhow-ai/knowledge-graph-studio | 927 | — | — | 公司已转型 |
| tigergraph/graphrag | 19 | 2026-08-20 | — | 否（极小） |

## 附录 B：未核实 / 未找到可靠来源的条目

以下条目在本次调研中**没有找到 2025–2026 年的一手厂商文档或代码证据**，不应作为决策依据：

1. **Ontotext** 的 GraphRAG 产品能力
2. **data.world** 的 GraphRAG 产品能力
3. **TigerGraph / ArangoDB / Memgraph / NebulaGraph** 是否具备自动 schema 归纳能力
4. **Writer Knowledge Graph / Glean** 是否具备构建期冲突检测消解（两者均未在公开文档中提及）
5. **华为云** ModelArts Versatile GraphRAG 的 schema 与冲突处理细节；GES 3.0 的 Graph+AI 能力目前只有路线图，未 GA
6. **蚂蚁 KAG** 是否有构建期冲突检测消解
7. **Zep 商业 SaaS** 的具体定价
8. **FalkorDB GraphRAG Server** 的具体定价
9. **NebulaGraph Fusion GraphRAG** 自称的"5–10 倍效率提升"缺乏可复现的第三方验证
10. **LightRAG"更新处理时间减少约 70%"** 来自第三方汇总，未在官方 README 中找到该数字的原始出处

## 附录 C：本次调研中发现的一处网络流传的错误说法

**说法**："LazyGraphRAG 已包含在开源 Microsoft GraphRAG 库 2.7.0+ 版本中，可以 `pip install` 后直接使用。"（见 particula.tech 等第三方博客）

**核实结果：不成立。** 依据：
1. `docs/query/overview.md` 列出的检索方式只有 Local / Global / DRIFT / Basic Search + Question Generation
2. 源码 `packages/graphrag/graphrag/query/structured_search/` 下只有 `basic_search` / `drift_search` / `global_search` / `local_search`
3. CLI `main.py` 的 `SearchMethod` 枚举只有 LOCAL / GLOBAL / DRIFT / BASIC
4. 全仓库对 "lazy" 的搜索命中仅为 `docs/blog_posts.md` 里指向 MSR 博客的链接，以及若干无关的 lazy import

**正确说法**：LazyGraphRAG 是 MSR 的研究方法，**没有开源实现**，只在微软产品中落地——Microsoft Discovery 和 Azure Local / Azure Arc 的 Agentic Retrieval（原 Edge RAG，2026-06 扩展版本 0.9.3，**Preview** 状态）。
