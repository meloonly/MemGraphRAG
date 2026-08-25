# 本体归纳 × 冲突消解：MemGraphRAG 两个卖点的 prior art 地图

> 调研日期：2026-08-25。本文聚焦 MemGraphRAG 最核心的两项主张，做**新颖性去重**式的深挖。
> 方案清单与能力矩阵见 [01-academic-graphrag.md](./01-academic-graphrag.md)；工业产品覆盖情况见 [04-industry-landscape.md](./04-industry-landscape.md)。
> 所有 arXiv 编号均已通过 arXiv API 核对标题一致。

---

## 0. 结论

**schema 层**：「自底向上用 LLM 从语料归纳 type-level schema 并让它参与检索」不只是被做过，而是**在 2025 年 10 月的一篇综述里被正式命名并归类为一条独立范式**（[arXiv 2510.20345](https://arxiv.org/abs/2510.20345) §3.2 "Bottom-up Ontology Schema Construction: KGs for LLMs"），并给出了代表工作序列 GraphRAG/OntoRAG → EDC → AdaKGC → AutoSchemaKG。写作时不能再声称这是未被探索的方向。

**冲突消解**：MemGraphRAG 的冲突分类体系，几乎与 2024 年 5 月一篇 KG 不确定性综述的 knowledge delta 分类**一一对应**（[arXiv 2405.16929](https://arxiv.org/abs/2405.16929)：duplicates / granularity / contradictions，timeliness 归入 contradictory），连消解策略（保留更具体者 + 携带 provenance）都对得上。机制层面：多智能体检测+消解+schema 约束 = KARMA；连通分量级仲裁 = ArbGraph / CRAG-IKG；时间冲突 = Graphiti 的 bi-temporal（更严谨）。

**真正剩下的交集**：把上述一切放到 **GraphRAG 索引构建期、单语料内、用归纳出的 schema 作为冲突检测的结构约束**，并端到端证明它提升下游 QA。KARMA 做了构建期但不评下游检索；ArbGraph / ConflictRAG / TruthfulRAG 评下游但在查询期做且不落地成持久图；CRAG-IKG 两端都有但 schema 与冲突信号都是外生的。**这个交集是空的**，MemGraphRAG 的实际贡献落在这里。

**一个对写作有直接影响的观察**：MemGraphRAG 的参考文献列表里没有 AutoSchemaKG、KARMA、Graphusion、EDC、Graphiti/Zep、ConflictRAG、TruthfulRAG、ArbGraph 中的任何一篇，也没有 truth discovery / knowledge fusion 这条经典线。它在相关工作里只把 KAG、OG-RAG、Youtu-GraphRAG 归为 "schema-guided approaches" 并批评其人工成本高。这个引用缺口正好落在两个卖点的核心区域。

---

## 1. 主题 A：本体 / schema 约束的 KG 构建与 KG-RAG

### 1.1 三项最接近的先行工作

#### AutoSchemaKG / ATLAS —— 自底向上 schema 归纳 + 概念节点参与检索

HKUST CSE + 华为 Theory Lab · ACL 2026（venue 未独立核对）· [arXiv 2505.23628](https://arxiv.org/abs/2505.23628) · [GitHub](https://github.com/HKUST-KnowComp/AutoSchemaKG)

完全不需要预定义 schema。三阶段抽取 entity-entity / entity-event / event-event 三类三元组，再通过 **conceptualization** 把具体实体、事件、关系抽象成 concept 节点，形成动态归纳的 schema。在 Dolma 1.7 的三个子集上处理 5000 万+ 文档，构建 ATLAS 系列图谱（900M+ 节点、5.9B 边）。schema 与人工 schema 的语义对齐度：arXiv 版写 95%，ACL 正式版写 92%。

**关键：schema 确实参与检索**。concept 节点是图的一等公民（ATLAS-Wiki 有 8.09M concepts、1.041B conceptualization 边），论文明确论述其作用是「连接互不相通的子图」，而传统 OpenIE 缺少 concept generation 导致无法桥接子图，并**直接反映在 PageRank 类检索的节点权重上**。实验把 ATLAS 接到 HippoRAG2 和 Think-on-Graph 上做多跳 QA 与 FELM 事实性检测。

**与 MemGraphRAG 的关系**：这是「ontology induction」新颖性的**最强反例**。差异在于 AutoSchemaKG 抽象的是**节点**（entity → concept），不是 type-level 的 **schema 三元组** `(t_h, r, t_t)`；没有频次阈值晋升这个显式去噪算子；无冲突消解模块；规模导向（web-scale）而非单语料 RAG 索引导向。

#### Youtu-GraphRAG —— 同一 schema 贯通构建与检索

腾讯优图 + Monash · **ICLR 2026**（仓库描述已确认）· [arXiv 2508.19855](https://arxiv.org/abs/2508.19855) · [GitHub](https://github.com/TencentCloudADP/youtu-graphrag)

引入 seed graph schema `S = ⟨S_e, S_r, S_attr⟩` 约束抽取 agent 并支持自动扩展；在 schema 之上做 dually-perceived community detection 得到四层知识树；**检索侧 agentic retriever 解读同一份 schema**，把复杂查询拆成 schema 对齐的原子子查询并迭代反思。

**与 MemGraphRAG 的关系**：这是「schema 作为构建与检索的统一媒介」这个 idea 最直接的先行工作，也是 MemGraphRAG 自己在引言里点名批评的对象。差异：schema 是「种子 + 自动扩展」而非纯粹从零归纳；schema 在检索侧的角色是 agent 的查询分解指导，而不是一个自带 embedding 索引、可被 query 直接召回的检索层；没有冲突消解；抽象层用 community detection 而非 schema 三元组。

需要注意的是，MemGraphRAG 批评它「泛化受限、人工成本高」这一点在 seed schema 上部分成立，但 Youtu-GraphRAG 明确主张迁移新领域只需「种一个小 schema」。

#### EDC (Extract–Define–Canonicalize) —— 自生成 schema + schema 检索器

NUS · EMNLP 2024 · [arXiv 2404.03868](https://arxiv.org/abs/2404.03868) · [GitHub](https://github.com/clear-nus/edc)

三阶段：open IE → schema definition（让 LLM 为 schema 组件生成自然语言定义）→ post-hoc canonicalization（按定义的向量相似度规范化）。有预定义 schema 时对齐之，没有时**自动构造 schema 并自我规范化**。另训练一个 Schema Retriever，以 RAG 方式检索与输入文本相关的 schema 元素回灌抽取 prompt，支持远大于 context window 的 schema。

**含义**：「schema 由语料自动生成 + schema 本身被检索」这一对组合在 **2024 年 4 月**就成立了。差异是 EDC 的 schema 检索服务于**抽取**而非下游 QA；只规范化 relation（README 明说 entity type 规范化是 future work）；无频次统计、无冲突消解、无三层索引。

### 1.2 其他 schema/ontology 约束工作

| 方案 | 出处 | 机制 | 与 MemGraphRAG 的关系 |
|---|---|---|---|
| **KAG** | 蚂蚁 + 浙大 · [2409.13731](https://arxiv.org/abs/2409.13731) · [GitHub](https://github.com/OpenSPG/KAG) | LLMFriSPG 表示，按 DIKW 分层；同一 knowledge type 上同时兼容 schema-free 抽取与 schema-constrained 专家构建；**KG 与原文 chunk 互索引**；logical-form-guided 混合推理；概念语义推理做 knowledge alignment 以缓解 OpenIE 噪声。多跳 QA F1 提升 19.6%–33.4% | 互索引 = fact-evidence grounding 的同一思想，早近两年；「知识对齐缓解 OpenIE 噪声」与 schema 去噪目标一致。差异：schema 预先定义 |
| **OG-RAG** | Microsoft · EMNLP 2025 · [2412.15235](https://arxiv.org/abs/2412.15235) | 领域 ontology 把文档组织成超图，超边封装 ontology 锚定的概念簇；set cover + 余弦相似取最小超边覆盖。报告事实召回 +55% | ontology 外部给定（top-down），但「用本体结构控制检索粒度」同源 |
| **OntoRAG** | [2506.00664](https://arxiv.org/abs/2506.00664) | 自动化管线从非结构化知识库派生 ontology（web scraping → PDF 解析 → hybrid chunking → 抽取 → KG → ontology 生成）。comprehensiveness 胜率 85%（vs vector RAG）、75%（vs GraphRAG 最佳配置） | **同样自底向上从语料导出 ontology 用于 RAG，早一年**。差异：ontology 是最终产物/sensemaking 载体，没有独立可检索的 schema 三元组层，无频次去噪与冲突消解 |
| **Graphusion** | [2407.10794](https://arxiv.org/abs/2407.10794) · [2410.17600](https://arxiv.org/abs/2410.17600) | 零样本 KGC 三步：topic modeling 出 seed entities → LLM 抽候选三元组 → **fusion 模块做 entity merging + conflict resolution + novel triplet discovery**。配套 TutorQA | **横跨两个主题的关键 prior art**：2024 年就在做「全局融合裁决」。注意 MemGraphRAG 批评「自底向上聚类式社区摘要易放大错误」对它不适用——Graphusion 走的是全局融合而非摘要。差异：conflict resolution 粒度较粗（每个实体对挑最好的关系），不分类型、不回取 provenance、无 schema 层 |
| **SAC-KG** | ACL 2024 · [2410.02811](https://arxiv.org/abs/2410.02811) | Generator / **Verifier** / Pruner 三件套迭代构建多层领域 KG，Verifier 依 RuleHub 规则纠错。百万节点、89.32% precision | Verifier 是规则驱动的三元组一致性校验，比 MemGraphRAG 的冲突检测更弱（判单条正确性，非跨三元组矛盾） |
| **GraphJudge** | EMNLP 2025 · [2411.17388](https://arxiv.org/abs/2411.17388) · [GitHub](https://github.com/hhy-huang/GraphJudge) | 实体中心文本去噪 + knowledge-aware SFT（把 triple classification 改造成 graph judgement 微调 LLaMA-2，准确率 >90%）+ 用微调模型过滤错误三元组 | 「用专门模型判定三元组质量」是冲突检测的替代路线，但判单条真伪而非相互矛盾 |
| **iText2KG** | [2409.03284](https://arxiv.org/abs/2409.03284) | 增量、主题无关、零样本 KG 构建：Document Distiller + Incremental Entity/Relation Extractor + Graph Integrator。明确针对「未消解与语义重复的实体/关系导致图不一致」 | 增量式实体/关系消重与 duplicate 冲突处理同源，但不做矛盾裁决，无 schema 层 |
| **Triplex** | SciPhi.AI · [HuggingFace](https://huggingface.co/SciPhi/Triplex) | Phi-3-3.8B 微调的三元组抽取模型，**schema 条件化**（prompt 显式接收 `entity_types` 与 `predicates` 两个 JSON 列表）。宣称相比 GPT-4 降本 98% | 「仅用 schema 约束抽取」这一类的典型，schema 完全外部给定且不参与检索。非同行评议（model card） |
| **OMD-GraphRAG** | [2603.25152](https://arxiv.org/abs/2603.25152) | ontology-guided 抽取（schema 注入 prompt + **post-hoc type checking**：校验 `type(h) ∈ dom(r)`、`type(t) ∈ range(r)`，违约丢弃）+ 多维社区聚类 + 双通道检索融合 | dom/range 类型校验正是「ontology 级结构约束」用于冲突检测的更严格版本；区别是 schema 预定义，且校验用于丢弃而非裁决 |
| **HCG-RAG** | [2607.22592](https://arxiv.org/abs/2607.22592) | 自动领域规格化管线构建 schema 约束的层次因果图，**当作图引导的检索过滤器**；节点数少 3–20 倍而效果持平 | 验证了「typed schema 作检索过滤器」的价值，但同时给出**不利的边界条件**：只在具备可发现层次因果结构的领域（如癫痫），高层组织才优于扁平实体-关系检索；文学叙事上扁平反而更好 |
| **LLMs4OL** | ISWC 2023–2026 系列 · [GitHub](https://github.com/sciknoworg/LLMs4OL-Challenge) | LLM 做 ontology learning 的标准化 shared task。任务框架六项含 term typing、taxonomy construction、relation extraction；2025 版四大任务覆盖 7 个领域 | **MemGraphRAG 的「实体替换成类型再归纳 schema 三元组」在 OL 术语里就是 term typing + non-taxonomic RE 的组合**，这两项任务自 2024 年起就有公开 benchmark 与基线。该能力本身不是新任务，新的是它在 GraphRAG 索引里的用法 |

### 1.3 工业界：schema 在 LLM-KG 工具链里的现状

| 工具 | schema 能力 | 与 MemGraphRAG 的关系 |
|---|---|---|
| **Neo4j LLM Knowledge Graph Builder** · [features 文档](https://neo4j.com/labs/genai-ecosystem/llm-graph-builder-features/) | 四种 schema 来源：预置下拉、手填、从已有 Neo4j 库拉现有 schema、**粘贴文本让 LLM 分析出建议 schema（`Get Schema From Text`，支持 RDF ontology 输入）**。API 为 `POST /schema` 与 `POST /populate_graph_schema`。另有 "Graph schema consolidation"：未配置 schema 时用一次 LLM 调用整合清理自动生成的图 | `populate_graph_schema` + schema consolidation 已是产品化的「从文本归纳 schema 并回过头规整图」，只是 schema 不作为检索层，且是一次性 LLM 归纳而非频次统计晋升 |
| **Neo4j `neo4j-graphrag-python`** | 从 1.8.0 起 `schema="EXTRACTED"`（**或 `schema=None`，即默认值**）用 `SchemaFromTextExtractor` 从文本自动抽出完整 `GraphSchema`（node types / relationship types / property types / 连接模式），再用这份 guiding schema 约束全语料抽取 | **自动 schema 归纳在这里已是默认行为**（详见 [04-industry-landscape.md](./04-industry-landscape.md) §3.1） |
| **LlamaIndex** · [Property Graph Index 文档](https://developers.llamaindex.ai/python/framework/module_guides/indexing/lpg_index_guide/) | `SchemaLLMPathExtractor` 用 pydantic + 结构化输出 + 校验做**严格** schema 约束（`possible_entities` / `possible_relations` / `kg_validation_schema` / `strict`）；`DynamicLLMPathExtractor` 把传入类型当作**初始 ontology 并鼓励扩展** | `DynamicLLMPathExtractor` 的「初始 ontology + 鼓励扩展」与 Youtu-GraphRAG 的 seed schema 同一设计。官方文档一手观察值得注意：**即使 `strict=False`，LLM 也倾向紧贴给定 schema、很少越界** |
| **LangChain `LLMGraphTransformer`** · [API 参考](https://reference.langchain.com/python/langchain-neo4j/graph_transformers/llm/LLMGraphTransformer) | `allowed_relationships` 支持 `List[Tuple[source, type, target]]` 的**有向三元组约束**，`strict_mode=True` 默认过滤不符元素 | `(source_type, relation_type, target_type)` 元组**正是 MemGraphRAG 的 schema 三元组 `(t_h, r, t_t)` 的形式**，只是方向相反——这里人工给定并用于过滤，MemGraphRAG 是归纳出来并用于过滤 + 检索 |
| **FalkorDB GraphRAG-SDK** | `Ontology.from_sources(method="llm" \| "grounded")` 自动起草本体（grounded 模式锚定 Schema.org / DBpedia）；`suggest_schema_extensions()` 返回增量提议；**15 个方法的 Ontology Evolution API** | **工程化程度超过 MemGraphRAG**：有本体演进、外部词表 grounding、增量 schema 提议 |
| **WhyHow.ai** · [schemas 仓库](https://github.com/whyhow-ai/schemas/) · [技术博文](https://medium.com/enterprise-rag/introducing-schema-controlled-automated-knowledge-graphs-02c7f00c3cf3) | JSON schema 定义 entity/relation/pattern；三种建图方式含 seed questions（用问题列表自动生成小本体引导抽取）；`generate_schema(documents=...)` 自动生成 schema。后端是**多智能体分阶段专用模型**（entity definition/extraction、relevancy check、relationship detection、pattern alignment） | 「多智能体分阶段 + pattern alignment」与 MemGraphRAG 的 multi-agent + schema-instance alignment 结构相近，时间更早，但是商业实现、无公开论文与评测。**注意该公司已转型做诉讼 AI**，不再是可依赖的 GraphRAG 供应商 |
| **Stardog / Graphwise（Ontotext + SWC 合并）** | 语义技术阵营的立场是**本体优先、自上而下**：RDF/OWL/SHACL 作为 semantic backbone，查询时逻辑推理。GraphDB 11 加了增强 GraphRAG、entity linking 消歧服务和 MCP 支持 | **与 MemGraphRAG 是方法论对立面**——主张 schema 应是人工治理的资产而非语料的统计产物。这构成对「自底向上归纳 schema」的合理质疑面：可审计性、治理、跨语料复用 |

### 1.4 直接回答：这件事被谁做过？

> 「自底向上用 LLM 从语料归纳 type-level schema 并把它作为检索层的一部分」，已被谁做过？是仅用于约束抽取，还是也参与检索/推理？

**「自底向上归纳 schema」已被做过，且已是被命名的成熟范式**：AutoSchemaKG、EDC、OntoRAG、Graphusion、AdaKGC 是代表工作，综述 [2510.20345](https://arxiv.org/abs/2510.20345) §3.2 已把它作为独立范式（data-to-schema）系统梳理。工业界的 Neo4j `populate_graph_schema`、LlamaIndex `DynamicLLMPathExtractor`、FalkorDB `Ontology.from_sources`、WhyHow `generate_schema` 都是这一能力的产品化。

**「schema 参与检索」也已被做过，但形态分四种，各自与 MemGraphRAG 只部分重合**：

| 形态 | 代表工作 | schema 在检索中的角色 |
|---|---|---|
| 抽象节点入图，影响图算法 | AutoSchemaKG（+ HippoRAG2 / ToG） | concept 节点桥接子图、改变 PageRank 节点权重 |
| 同一 schema 解读查询 | Youtu-GraphRAG | agentic retriever 用 schema 做查询分解与路由 |
| schema 图作检索过滤器 | HCG-RAG、OMD-GraphRAG | typed 图裁剪候选、dom/range 校验剔除违规边 |
| schema 检索服务抽取（非下游 QA） | EDC Schema Retriever | 召回相关 schema 元素回灌抽取 prompt |

**未找到可靠来源表明有人做过的确切形态**：把 type-level **schema 三元组**本身建成一个带独立稠密索引、可被用户 query 直接并行召回、且与 fact 层和 passage 层双向连通的检索层。这是主题 A 上真正剩下的差异点，但它是上述已有形态的**组合与工程化**，而非新概念。

---

## 2. 主题 B：知识冲突检测与消解

### 2.1 冲突分类的理论基础（一个高度重合的先行分类）

#### Uncertainty Management in the Construction of Knowledge Graphs: a Survey ← 威胁最大的一篇

2024-05 · [arXiv 2405.16929](https://arxiv.org/abs/2405.16929)

给出 KG 构建的完整不确定性管线：Knowledge Alignment → Knowledge Fusion → Consistency Checking。原文明确写道，Knowledge Alignment 的任务是识别抽取事实与 KG 之间的 **duplicates、differences of granularity 和 contradictions**。它进一步把导致冲突的 knowledge delta 分成两类：

- **Granularity**（涵盖 fuzziness、incompleteness、vagueness——知识不必然为假但特异度不同，例：用 city 还是 country 描述事件地点）
- **Contradictory**（涵盖 invalidity、ambiguity、**timeliness**——必有一部分为假）

还给出显式消解策略：若新事实比图中事实更 specific 则替换并提升该源置信度（例："Joe Biden is president of a North America country" vs "Joe Biden is President of the USA" → 保留更具体者，并可把 "USA is a country in NA" 反哺补图），全程携带 **provenance 与 confidence score**。文中还区分 objective knowledge（单一真值）与 subjective knowledge（依语境可并存多值）。

**与 MemGraphRAG 的对应**：mutual/contradictory、granularity、duplicate、temporal(=timeliness) 四类几乎一一对应；「只把真矛盾判为 hard conflict、granularity 类保留」对应该文的 objective/subjective 与「保留更具体者」策略；「结合来源 passage 证据裁决」对应该文的 provenance + confidence 机制。**差异**：该综述是 symbolic/probabilistic 视角、面向多异构源与既有 KG，不涉及 LLM 智能体实现，也不面向 RAG 下游。MemGraphRAG 可以视为它的 LLM 化、单语料、GraphRAG 化实例。

#### Knowledge Conflicts for LLMs: A Survey

EMNLP 2024 · [arXiv 2403.08319](https://arxiv.org/abs/2403.08319) · [GitHub](https://github.com/pillowsofwind/Knowledge-Conflicts-Survey)

三分类：**context-memory**（外部上下文 vs 参数化知识）、**inter-context**（多份上下文之间，RAG 场景典型）、**intra-memory**（模型内部对同义问法给出分歧答案）。溯源到 Longpre et al. 2021 与 Chen et al. 2022。

**定位**：MemGraphRAG 处理的是纯粹的 **inter-context 冲突**，创新点在于把它具体化到三元组层面并在索引期解决，而非在生成期。这个定位是清楚的，但分类体系本身完全沿用既有框架。

#### 经典 truth discovery / knowledge fusion 线

经 [Knowledge-Graph-Tutorials-and-Papers 精选表](https://github.com/heathersherry/Knowledge-Graph-Tutorials-and-Papers/blob/master/topics/Knowledge%20Fusion%2C%20Cleaning%2C%20Evaluation%20and%20Truth%20Discovery.md) 汇总：Truth Discovery with Multiple Conflicting Information Providers on the Web (TKDE 2008)、Integrating conflicting data: the role of source dependence (VLDB 2009)、Knowledge Vault (KDD 2014)、From data fusion to knowledge fusion (VLDB 2014)、Triple Trustworthiness Measurement for KG (WWW 2019)、Efficient KG accuracy evaluation (VLDB 2019)。

**含义**：「多源冲突 + 源可靠性 → 判定真值」在 KG 社区有近二十年积累。MemGraphRAG 的 `A_res` 用 LLM 读原文裁决，可视为把 source-reliability 加权替换成 LLM 语义判断——**放弃了可校准的置信度，换取了对自然语言证据的直接理解**。这是审稿人容易追问的取舍点。

### 2.2 构建期的多智能体冲突消解：最强的直接 prior art

#### KARMA

NeurIPS 2025 spotlight（venue 未独立核对）· [arXiv 2502.06472](https://arxiv.org/abs/2502.06472)

九个协作智能体覆盖 entity discovery、relation extraction、**schema alignment**、**conflict resolution**，迭代解析文档、验证抽取知识、在**遵守领域 schema** 的前提下并入既有图。跨智能体交叉验证；**Conflict Resolution Agents 通过 LLM 辩论机制与证据聚合消解逻辑不一致**，检出矛盾后分类为 agree / contradict 并决定 discard / flag / integrate。1200 篇 PubMed 文章上识别出最多 38,230 个新实体，LLM 验证正确率 83.1%，**冲突边减少 18.6%**。

**这是最贴近的一篇**：多智能体分工（抽取 / 对齐 / 冲突消解）、schema 约束下的冲突检测、证据驱动裁决、「保留 vs 修正 vs 删除」三档动作，全部对应。而且 KARMA 报告了 MemGraphRAG 没有报告的指标——**冲突边减少比例**，即对构建质量的直接度量。

**差异**：面向向既有领域 KG 增量补充（KG enrichment）而非从零构建 GraphRAG 索引；schema 是领域给定的；没有三层索引与检索算法，不评测下游 QA；LLM 辩论 vs 单 agent 回取原文裁决是实现差异。

#### DIAL-KG

2026-03 preprint · [arXiv 2603.20059](https://arxiv.org/abs/2603.20059)

schema-free 增量 KG 构建闭环：Dual-Track Extraction → **Governance Adjudication**（保真性与时效性，判定新事实是补充还是替换）→ **Schema Evolution**（从验证过的知识归纳新 schema 指导下一轮），由 Meta-Knowledge Base 编排。报告 Δ-Precision ≥ 0.97、过期知识废弃 D-HP > 0.98。

**这是「schema 归纳 + 冲突消解」组合撞车最严重的一篇**，但只做 KG 构建，不含 RAG 检索与生成链路。

### 2.3 查询期的冲突检测与消解

| 方案 | 出处 | 机制 | 差异 |
|---|---|---|---|
| **ConflictRAG** | [2605.17301](https://arxiv.org/abs/2605.17301) | 两阶段检测（MLP 分类头把文档对分 no-conflict/factual/temporal/opinion 四类，置信度 < 0.7 才路由给 LLM 精判，准确率 90.8%）；**type-adaptive 消解**，factual 用 Entropy-TOPSIS 五准则决策（authority/recency/relevance/specificity/consistency），比人工启发式提升 7.1%；提出 CARS 指标 | **「先分型再按型施策」这个核心结构已完整实现**，冲突类型集合与 MemGraphRAG 部分重叠。差异：查询期对检索文档做、不落地成图。其可校准置信度与显式 MCDM 权重比纯 LLM 裁决更可解释 |
| **ArbGraph** | [2604.18362](https://arxiv.org/abs/2604.18362) · [GitHub](https://github.com/1212Judy/ArbGraph) | arbitrate-first generate-later 三段：拆 atomic claims 并过滤 → 建 **Evidence Graph，边集显式划分 `E = E_sup ∪ E_con`**（相似度剪枝把 O(\|V\|²) 成对验证降下来）→ intensity-driven 迭代 credibility 仲裁 | **「在冲突结构上做群体级仲裁而非逐条打分」与「对冲突连通分量整体消解」高度同构**——原文把图当作 conflict-aware arbitration 的计算框架。差异：查询期、对 claim 做、不产出持久 KG、无 schema 约束 |
| **TruthfulRAG** | AAAI 2026 · [2511.10375](https://arxiv.org/abs/2511.10375) | 自称首个用 KG 消解 RAG 中 **factual-level** 知识冲突的框架：Graph Construction → query-aware Graph Retrieval → **基于熵的过滤**定位冲突元素 | 同样「用 KG 把冲突具体化到事实层再消解」，动机论述相似。差异：处理 context-memory 冲突（外部 vs 参数化），查询期临时建图；MemGraphRAG 处理 inter-context，索引期持久建图 |
| **CRAG-IKG** | IEEE ECCST 2025（仅取得摘要）· [DOI](https://doi.org/10.1109/eccst68196.2025.11441168) | 面向 OCR 噪声富冲突工业 KG。离线：学出校准的 triple prior confidence，并**在 conflict cluster 内**精化文件级 source reliability；在线：加权 KG 上跑 **personalized PageRank** + 稠密文本相关度 + 验证分数融合，conflict-aware normalization 对竞争 claim 排序并**暴露不确定性 + 引用** | **「conflict cluster」就是冲突三元组的连通分量，且把 PPR 检索与冲突感知归一化耦合**——构造几乎相同。**关键差异是处理哲学**：CRAG-IKG 选择「不剪枝、把竞争 claim 排序并暴露不确定性」，MemGraphRAG 选择「在索引期把冲突消解掉」。前者对工业审计更友好，后者对 QA 准确率更直接 |
| **FaithfulRAG** | 厦门大学（**同课题组前作**）· ACL 2025 · [2506.08938](https://arxiv.org/abs/2506.08938) | 显式建模参数化知识与检索上下文的 fact-level 差异：self-fact mining → contextual knowledge alignment → self-think。批评已有方法靠强压参数化知识来实现忠实性，反而破坏内部知识结构 | MemGraphRAG 是这条线的延续——把「fact-level 冲突建模」从查询期（context vs memory）搬到索引期（fact vs fact）。演进逻辑清楚，但意味着该概念框架在自家前作中已确立 |

### 2.4 时序知识与时效性

**Graphiti / Zep** · [arXiv 2501.13956](https://arxiv.org/abs/2501.13956) · [GitHub](https://github.com/getzep/graphiti)（30,268★）· [temporal model 文档](https://getzep-graphiti.mintlify.app/concepts/temporal-model)

**bi-temporal 模型**，每条边带四个时间戳：`t_created` / `t_expired`（事务时间线：系统何时知道、何时判定被取代）与 `t_valid` / `t_invalid`（有效时间线：现实世界中何时开始、停止为真）。同时处理绝对时间戳与相对时间戳（"I started my new job two weeks ago"）。**失效机制**：新边引入时用 LLM 把它与语义相关的既有边比对以识别潜在矛盾；识别到时间重叠的矛盾时把旧边的 `t_invalid` 设为新边的 `t_valid`，并按事务时间线**一贯优先新信息**；旧边被关闭而非删除，历史可查、支持 point-in-time 查询。

**这是 temporal conflict 处理的最强 prior art，建模上更严谨**。合理的质疑是：把时间冲突当作要「消解」的噪声而不是要「建模」的双时间线，是一种信息损失。

其他：**T-GRAG**（[2508.01680](https://arxiv.org/abs/2508.01680)，标题即「Resolving Temporal Conflicts and Redundancy」，五组件含三层交互检索器，配套 Time-LongQA）、**TG-RAG**（[2510.13590](https://arxiv.org/abs/2510.13590)，bi-level 时序图，同一实体对在不同时间的关系保留为不同边，增量更新只为新时间节点生成摘要并沿祖先路径传播）。

### 2.5 冲突相关 benchmark（MemGraphRAG 未使用）

| Benchmark | 出处 | 内容与结论 |
|---|---|---|
| **WikiContradict** | IBM Research，NeurIPS 2024 D&B · [2406.13805](https://arxiv.org/abs/2406.13805) · [HF](https://huggingface.co/datasets/ibm-research/Wikipedia_contradict_benchmark) | 253 条人工标注实例。结论：给两段矛盾事实时，**所有**模型都难以生成准确反映冲突性的回答，隐式冲突尤其困难 |
| **CONFLICTS** | "DRAGged into Conflicts" · [2506.08500](https://arxiv.org/abs/2506.08500) | 提出 RAG 知识冲突的新分类**并为每类给出期望模型行为**，专家标注。首个能追踪「模型如何处理冲突」而非只看「是否处理」的 benchmark。发现：显式提示模型对潜在冲突进行推理能显著改善回答质量 |
| **CONFACT** | IJCAI 2025 · [论文页](https://www.ijcai.org/proceedings/2025/1073) | 事实核查场景，问题配来自不同可信度来源的冲突信息。结论：把媒体背景信息注入检索与生成两阶段能显著提升冲突消解能力 |
| **NATCONFQA** | UncertaiNLP 2025 @ EMNLP · [2508.12355](https://arxiv.org/abs/2508.12355) | 从事实核查数据集低成本构造 conflict-aware 多答案 QA，**对所有答案对给出细粒度冲突标签**；要求模型不仅找全有效答案，还要指出具体哪对答案冲突 |
| **RAGUARD** | NeurIPS 2025 D&B | 从 PolitiFact claim + Reddit 检索构造**真实误导性证据**（非合成噪声），分 supporting / misleading / unrelated。结论：面对可能误导的检索，**所有** RAG 系统都不如自身零样本基线，而人类标注者始终更好 |

**未取得一手链接、请勿直接引用**：ContraDoc、RAMDocs、ConfRAG（仅出现在检索引擎摘要中）。

### 2.6 直接回答：有没有「GraphRAG + 冲突消解」的直接同类工作？

**有，而且不止一项。**按与 MemGraphRAG 的接近程度排序：

1. **KARMA**（NeurIPS 2025 spotlight）—— 构建期、多智能体、schema 约束下的冲突消解
2. **CRAG-IKG**（ECCST 2025）—— conflict cluster + 加权 PPR 检索，构造几乎相同但处理哲学相反
3. **DIAL-KG**（2026-03）—— schema 归纳 + Governance Adjudication + 元知识库
4. **ArbGraph**（2026-04）—— 支持/矛盾边构成的证据图 + 群体级迭代仲裁
5. **ConflictRAG**（2026-05）—— 冲突分型 + 分型消解
6. **TruthfulRAG**（AAAI 2026）—— 用 KG 做事实级冲突消解
7. **T-GRAG**（2025-08）—— GraphRAG 的时序冲突与冗余消解
8. **Graphusion**（2024）—— LLM KGC 的全局融合含显式 conflict resolution，时间最早

---

## 3. 最终判断：新颖性还剩多少空间

### schema 层：剩余空间小，约为「组合 + 一个新算子 + 一个实证发现」

三个层次的挤压：**范式层面已被命名占满**（[2510.20345](https://arxiv.org/abs/2510.20345) §3.2）；**「schema 参与检索」已被四种形态覆盖**；**形式化定义也不新**（`(t_h, r, t_t)` 在 LangChain `allowed_relationships` 元组、LlamaIndex `kg_validation_schema`、OMD-GraphRAG 的 dom/range 校验里早已是标准做法，差别只在「人给」还是「归纳」）。

真正剩下的三点：

1. **schema 三元组作为一等可检索层**：自带稠密索引、可被 query 直接并行召回、与 fact 层和 passage 层双向连通。未找到做过这个确切形态的可靠来源，但它是已有形态的组合。
2. **频次阈值晋升作为显式去噪算子**：candidate → stable 的统计晋升，把 schema 归纳同时变成一个语料级噪声过滤器。与 Youtu-GraphRAG 的「高置信 pattern 自动扩展」精神相近但机制不同（频次统计 vs 置信度）。**这是最干净的一个小创新。**
3. **实证发现**：按 schema 频次过滤掉约 40% 低频三元组反而略微提升准确率（65.28% vs 64.85%）。有价值的可复现观察，支撑「大量抽取三元组是主题无关噪声」的判断。但 0.43 个百分点在单一设定下偏弱，且 HCG-RAG 已给出边界条件。

### 冲突消解：剩余空间更小

**分类体系几乎没有新意**（[2405.16929](https://arxiv.org/abs/2405.16929) 早两年就有 duplicates/granularity/contradictions + timeliness，ConflictRAG 覆盖了「分型后按型施策」）。**机制层面已被覆盖**（多智能体 = KARMA；连通分量/簇级仲裁 = ArbGraph、CRAG-IKG；provenance 原文裁决 = 经典 knowledge fusion + Graphusion；时间冲突 = Graphiti，更严谨）。

**取舍上还可能被质疑**：用 LLM 语义裁决替代可校准置信度（对比 CRAG-IKG 的 confidence/reliability 与 ConflictRAG 的 Entropy-TOPSIS）；用「消解时间冲突」替代「建模双时间线」（对比 Graphiti）。两点都可能被要求辩护。

**真正剩下的一点**：把上述一切放到 **GraphRAG 索引构建期、单语料内、用归纳出的 schema 作为冲突检测的结构约束**，并端到端证明它提升下游 QA。这个交集是空的。

### 最接近的 prior art（按威胁程度排序）

1. **KARMA** · [2502.06472](https://arxiv.org/abs/2502.06472) —— 多智能体 + schema 对齐 + 冲突消解 + 报告冲突边减少 18.6%。**同时覆盖两个卖点的方法骨架**
2. **AutoSchemaKG** · [2505.23628](https://arxiv.org/abs/2505.23628) —— 自底向上 schema 归纳 + 抽象层参与检索
3. **Youtu-GraphRAG** · [2508.19855](https://arxiv.org/abs/2508.19855) —— schema 贯通构建与检索，且被 MemGraphRAG 自己引用为对照
4. **Uncertainty Management in KG Construction** · [2405.16929](https://arxiv.org/abs/2405.16929) —— 冲突分类与消解策略的直接先行，早两年
5. **DIAL-KG** · [2603.20059](https://arxiv.org/abs/2603.20059) —— schema 归纳 + 构建期 adjudication + 元知识库
6. **ConflictRAG** · [2605.17301](https://arxiv.org/abs/2605.17301) 与 **ArbGraph** · [2604.18362](https://arxiv.org/abs/2604.18362) —— 分型消解、簇级仲裁的机制先行
7. **Graphiti / Zep** · [2501.13956](https://arxiv.org/abs/2501.13956) —— 时间冲突处理的更严谨方案
8. **LLM-empowered KGC survey** · [2510.20345](https://arxiv.org/abs/2510.20345) —— 不是方法竞品，但证明该范式已被命名归类，是新颖性主张最难绕过的一篇
