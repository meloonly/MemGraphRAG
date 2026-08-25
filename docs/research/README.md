# 市面上有哪些类似 MemGraphRAG 的 RAG 方案？—— 竞品与 prior art 调研

> 调研日期：2026-08-25。
> **核实口径**：文中 54 个 arXiv 编号已通过 arXiv API 逐一核对标题一致；所有 GitHub star 数、最后 push 时间、归档状态为当日通过 GitHub API 实测；厂商能力判断以官方文档或源码为准，不采信第三方博客。凡未取得一手来源的条目均显式标注。

## 文档结构

| 文档 | 内容 |
|---|---|
| 本文 | 总览：全景地图、最像的方案、能力矩阵、结论 |
| [01-academic-graphrag.md](./01-academic-graphrag.md) | 学术界 GraphRAG 方案清单（约 40 个方案，按技术路线分组）+ 四维能力矩阵 + 评估建议 |
| [02-agent-memory.md](./02-agent-memory.md) | 「记忆层 / agent memory」方案与产品（Mem0、Zep/Graphiti、Letta、cognee 等 20+ 个）+ 分层轴分析 |
| [03-schema-and-conflict-prior-art.md](./03-schema-and-conflict-prior-art.md) | 本体归纳与冲突消解两个卖点的 prior art 深挖 + 理论溯源 |
| [04-industry-landscape.md](./04-industry-landscape.md) | 工业界产品格局（云厂商、图数据库、开源框架、商业产品）+ 成本与增量更新现实 |

---

## 一、结论

**有，而且非常多。**按技术路线可分六类，其中与 MemGraphRAG 结构上真正同构的有 5 个。

更重要的结论是：**MemGraphRAG 的四项技术要点，没有一项是首创**。

| 要点 | 谁已经做了 | 占位程度 |
|---|---|---|
| type-level 本体 / schema 抽象层 | Youtu-GraphRAG(ICLR'26)、AutoSchemaKG、EDC(EMNLP'24)、KAG、OG-RAG、DIAL-KG；工业界 Neo4j 已做成**默认行为**、FalkorDB 做得更完整 | **强占位** |
| 多层 / 分层记忆 + 层间双向索引 | RAPTOR、MS-GraphRAG、KG-Retriever、SiReRAG、LinearRAG、Youtu-GraphRAG、HiRAG、E2GraphRAG（**「bidirectional index」这个词直接撞车**）、Zep/Graphiti（**三层 + 层间双向索引，同构度最高**） | **完全饱和** |
| 三元组冲突检测与消解 | KARMA(NeurIPS'25)、DIAL-KG、ConflictRAG、ArbGraph、TruthfulRAG(AAAI'26)、CRAG-IKG、Graphusion(2024)、T-GRAG；工业界仅 Zep/Graphiti 一家 | **中等占位**，但 index-time 全局消解仍稀疏 |
| Personalized PageRank 检索 | HippoRAG、HippoRAG 2、NodeRAG、CRAG-IKG | **零新颖性**（直接沿用 HippoRAG 代码底座） |

真正剩余的空间在**组合方式**：把 index-time（而非 retrieval-time）的全局冲突消解 + type-level schema 频次过滤，塞进 HippoRAG 的 PPR 管线，并让三层记忆做双向索引。这个交集目前确实是空的——KARMA 做了构建期消解但不评下游检索；ConflictRAG / ArbGraph / TruthfulRAG 评下游但在查询期做且不落地成持久图；Youtu-GraphRAG 有 schema 贯通但没有冲突消解；CRAG-IKG 两端都有但 schema 与冲突信号都是外生的。

---

## 二、全景地图：六条技术路线

```
① 记忆 / PPR 图传播 ——— MemGraphRAG 的直系血脉
   HippoRAG(NeurIPS'24) → HippoRAG 2(ICML'25) → 【MemGraphRAG】
   旁支：LinearRAG(ICLR'26，relation-free 零构图成本)、GFM-RAG(GNN)、NodeRAG(异构节点+PPR)

② 社区摘要 / 层次摘要 ——— 分层结构的源头
   RAPTOR(ICLR'24) · MS GraphRAG(2024-04，已进维护模式) · LazyGraphRAG(无开源实现)
   KG-Retriever · SiReRAG · ArchRAG · EraRAG · HiRAG · LeanRAG

③ 轻量图索引 / 工程效率 ——— 社区实际在用的
   LightRAG(EMNLP'25，39.1k★ 已超过 MS GraphRAG) · E2GraphRAG · PathRAG(AAAI'26)

④ 本体 / schema 驱动 ——— 对 MemGraphRAG 卖点(a)威胁最大
   Youtu-GraphRAG(ICLR'26，腾讯，已上云) · AutoSchemaKG(HKUST) · EDC(EMNLP'24)
   KAG(蚂蚁) · OG-RAG(MSR) · OntoRAG · Graphusion · DIAL-KG · OMD-GraphRAG · HCG-RAG

⑤ 冲突检测与消解 ——— 对 MemGraphRAG 卖点(b)威胁最大
   KARMA(NeurIPS'25 多智能体) · TruthfulRAG(AAAI'26) · ConflictRAG · ArbGraph
   CRAG-IKG(conflict cluster + PPR) · T-GRAG(时序冲突) · Graphiti(bi-temporal)

⑥ Agentic / RL / 不建图 ——— 路线之争
   ToG/ToG-2 · Graph-R1(RL) · LogicRAG(AAAI'26，主张完全不要预建图)
   StructRAG(主张结构应 query 时决定) · 微软 Foundry IQ(agentic retrieval)
```

此外还有一个**平行但不同赛道**的谱系：**agent memory 产品**（Mem0 64.0k★、Zep/Graphiti 30.3k★、cognee 30.2k★、Letta 24.4k★、MemOS 11.0k★ 等）。它们名字里都有 memory，但目标场景是「跨会话记住用户」，与 MemGraphRAG 的「静态语料多跳 QA」评测集**零重叠**——详见 §四。

---

## 三、最像的五个方案

### 1. Zep / Graphiti —— 结构上同构度最高

[arXiv 2501.13956](https://arxiv.org/abs/2501.13956) · [GitHub](https://github.com/getzep/graphiti)（30,268★，push 2026-08-21）

论文 §3.1 原文：*"This graph comprises **three hierarchical tiers of subgraphs**: an episode subgraph, a semantic entity subgraph, and a community subgraph."* 且 *"Episodes and their derived semantic edges maintain **bidirectional indices**"*。

| Graphiti | MemGraphRAG | 对应关系 |
|---|---|---|
| Episode subgraph（原始文本，non-lossy） | Passage Layer | ✅ 同为原始证据层 |
| Semantic Entity subgraph（实体 + fact 边） | Fact Layer | ✅ 同为事实层 |
| Community subgraph（实体簇 + 摘要） | Ontology Layer（type-level schema） | ⚠️ **位置对应，性质不同** |

**三层抽象度 + 层间双向索引 + 构建期 LLM 冲突消解**，逐项对应。真正的差异只有三处：最高层是 community 摘要还是 type-level schema；冲突裁决是否回溯原文取证（Graphiti 是**时间优先**，新的赢；MemGraphRAG 是**证据优先**，回原文比对）；增量在线 vs 离线批量。

**MemGraphRAG 论文没有和它比过。**如果要论证「schema 层优于 community 层」，Graphiti 是最该被拿来对比的系统。反过来，MemGraphRAG 在时效性表达上明显弱于 Graphiti——没有 valid/invalid 区间，做不了 point-in-time 查询。

### 2. Youtu-GraphRAG —— schema 维度最直接的竞争者

腾讯 + Monash，ICLR 2026 · [arXiv 2508.19855](https://arxiv.org/abs/2508.19855) · [GitHub](https://github.com/TencentCloudADP/youtu-graphrag)（1,250★）

用一份 graph schema **纵向贯通构图-索引-检索三端**，schema 约束抽取 agent 并支持自动扩展；四层知识树；agentic retriever 读懂同一份 schema 后拆解查询。**「schema 作为构建与检索的统一媒介」这个主张已被系统性实现，且已上线腾讯云 ADP 企业版。**

MemGraphRAG 的可辩护点：Youtu 是 seed schema 前置约束（人给种子），MemGraphRAG 是从 fact **后置归纳 + 频次过滤**，无需人工种子；Youtu 没有独立的 passage 证据层与 fact↔passage 双向索引；**Youtu 完全没有冲突消解**。

**风险**：MemGraphRAG 的 baseline 表里不含 Youtu-GraphRAG。

### 3. KARMA —— 「多智能体 + schema 对齐 + 冲突消解」的方法骨架

NeurIPS 2025 spotlight（venue 未独立核对）· [arXiv 2502.06472](https://arxiv.org/abs/2502.06472)

九个协作智能体覆盖实体发现、关系抽取、**schema 对齐**、**冲突消解**。Conflict Resolution Agent 用 LLM 辩论 + 证据聚合，分类 agree/contradict 后决定 discard/flag/integrate。报告**冲突边减少 18.6%**——这是 MemGraphRAG 没有报告的、对构建质量的直接度量。

**多 agent 分工的架构与 MemGraphRAG 几乎是同一设计模式**。差异：面向既有 KG 增量补充，schema 领域给定，不评测下游 QA。

### 4. AutoSchemaKG —— 「本体归纳」的最强反例

HKUST + 华为 · [arXiv 2505.23628](https://arxiv.org/abs/2505.23628) · [GitHub](https://github.com/HKUST-KnowComp/AutoSchemaKG)

完全不需要预定义 schema，通过 conceptualization 把实体/事件归纳为 concept 节点。**concept 节点确实参与检索**——论文明确论述其作用是「连接互不相通的子图」，并直接反映在 PageRank 类算法的节点权重上；实验把产出的 ATLAS 图谱接到 HippoRAG2 上。

差异：抽象的是**节点**（entity → concept），不是 type-level 的**schema 三元组**；没有频次阈值晋升算子；无冲突消解。

### 5. LinearRAG —— 性能上最强的对手，也是最关键的成本对照

PolyU，ICLR 2026 · [arXiv 2510.10114](https://arxiv.org/abs/2510.10114) · [GitHub](https://github.com/DEEP-PolyU/LinearRAG)

**relation-free** 三层图（passage / sentence / entity），只做轻量实体抽取，**构图零 LLM token 成本**，线性扩展。三层图 + 实体激活 + 全局重要性聚合排 passage，与 MemGraphRAG 结构高度同构。

二者是对同一问题（图质量差）的**两种相反解法：一个删关系，一个修关系**。而 MemGraphRAG 相对它仅 +2.10（59.25 vs 57.15），却要付出三 agent 冲突消解的索引期 LLM 成本——**这条成本-收益对照线是最需要正面回答的**。

---

## 四、一个常见的误判：agent memory 不是竞品

两个阵营的评测集**零重叠**，这是场景差异最硬的证据：

| 阵营 | 评测集 |
|---|---|
| MemGraphRAG 及其 baseline（HippoRAG / LightRAG / MS-GraphRAG / GFM-RAG） | HotpotQA、2WikiMultiHopQA、MuSiQue、GraphRAG-Bench |
| Mem0 / Zep / MemoryOS / MIRIX / A-MEM / SECOM / MemOS / Supermemory | LOCOMO、LongMemEval、ConvoMem、MemoryAgentBench |

「memory」这个词在两边指的是完全不同的东西：

| | MemGraphRAG 的 memory | agent memory 的 memory |
|---|---|---|
| 生命周期 | **构图期的临时全局状态**，索引完成后固化为图 | **产品的持久资产**，跨会话跨月存在 |
| 作用 | 让抽取 agent 有全局视野，抗主题漂移/冲突/碎片 | 让 agent 记住用户 |
| 主体 | 语料 | 用户 / agent |
| 隔离 | 一个语料一张大图 | **每用户一张小图，百万张** |

**真正的技术竞品只有 4 个**：Zep/Graphiti（唯一结构同构）、cognee（唯一有真 OWL/RDF 本体，是 top-down 与 bottom-up 的方法论对照）、Mem0^g（有 entity typing + 显式冲突检测/消解 + 图检索）、HippoRAG/HippoRAG 2（直系前身）。其余（Letta/MemGPT、A-MEM、MemoryOS、MemoryBank、MemOS、MIRIX、SECOM、Memobase、Supermemory、Papr、Basic Memory、txtai）都是「名字像」——分层轴分别是容量、时效、表示形式或并列类型，与 MemGraphRAG 的抽象度轴不同。

一个容易踩的坑：**Mem0^g 只有 entity typing（实体带类型），不是 type-level 关系模式**，这是最容易被误判为「有 schema 层」的一项。而有 schema 层的方案（cognee 的 OWL、Graphiti 的 Pydantic 类型、Memobase 的 profile 槽位、Papr Cloud 的 custom ontology）**全部是人预先给定的 top-down 本体**。

值得注意：**MemGraphRAG 直接建在其上的 HippoRAG 明确自称 schema-less**（论文原文 "our schema-less KG or hippocampal index"）。所以「加 schema 层」在 GraphRAG 谱系内是新的，但「有 schema」在 agent memory 谱系里并不新鲜——新的是**归纳方向**。

详见 [02-agent-memory.md](./02-agent-memory.md)。

---

## 五、工业界：企业今天要落地 GraphRAG 有哪些选择

**已 GA / 生产可用**：Amazon Bedrock KB GraphRAG（2025-03）、Neo4j Aura Agent（2026-02，$0.35/agent-hour）、腾讯云 ADP、阿里云 ADB-PG（SQL API）、百度千帆（¥0.4/标准页，最透明的定价）、FalkorDB GraphRAG Server（最接近纯 GraphRAG SaaS）、Writer / Glean / Stardog Voicebox（企业闭源）。

**三个需要知道的现状**：

1. **Microsoft GraphRAG 已退居二线。** README 自认 *"largely in maintenance mode, and won't be accepting new PRs or implementing new features"*（已从 README 原文核对），配套的 `Azure-Samples/graphrag-accelerator` 已归档。微软自己的产品化方向转向 **Foundry IQ**（2026-06 GA）的 agentic retrieval，**不是** graph-based RAG。社区转向有硬证据：LightRAG 39,147★ 已**超过** microsoft/graphrag 35,662★，且 RAGFlow 把 LightRAG 的 prompt 设为**默认**构图方法。
2. **schema 自动归纳不是差异化优势。** Neo4j `neo4j-graphrag-python` 从 1.8.0 起把它做成**默认行为**（`schema=None` 就会用 `SchemaFromTextExtractor` 从文本抽出完整 `GraphSchema` 再约束全语料抽取）；FalkorDB 做得更完整（`Ontology.from_sources()` 支持 LLM 与 grounded 两种发现模式，另有 15 个方法的 Ontology Evolution API）。
3. **构建期冲突消解几乎无人做——这是真正的空白。** 全场唯一在生产产品中实现的是 Zep/Graphiti。其余厂商做的都是 **entity resolution（实体去重）**，这是不同的问题：去重解决「IT」和「Information Technology」是同一实体，冲突消解解决「X 的 CEO 是 A」和「是 B」哪个对。Cognee 官方文档明确承认 *"There is no explicit conflict-resolution step"*，用的是 first-write-wins。

**两个避坑提醒**：Kuzu 已被 Apple 收购并归档（2025-10，已核实 `archived=true`）；WhyHow.ai 已转型做诉讼 AI，不再是 GraphRAG 供应商；`langchain_experimental` 于 2026-05-22 sunset，`LLMGraphTransformer` 需迁到 `langchain-neo4j`。

详见 [04-industry-landscape.md](./04-industry-landscape.md)。

---

## 六、对 MemGraphRAG 的启示

### 可辩护的定位

论文里已经写好的那句话最清晰、最可辩护：**"a universal high-quality graph constructor"**。消融实验显示替换 HippoRAG / MS-GraphRAG 的图后各自都涨点——这比「又一个 memory 系统」的叙事强得多。

**不宜作为主要卖点对外主张的**：「自动归纳 type-level 本体」——Neo4j 已做成默认行为、FalkorDB 做得更工程化、腾讯已上云。

**工业界真正的空白**：**证据优先的冲突消解 + 可审计的消解决策**。Graphiti 是时间优先（新的赢），Cognee 是 first-write-wins 并公开承认这是缺陷。如果能证明「证据优先」在政策文件、合同、技术手册这类**版本会变但没有显式时间戳**的语料上显著优于「时间优先」，并给出消解决策的审计轨迹，这条线有产品化价值。

### 最需要补的工作

1. **加 baseline**：Youtu-GraphRAG（同为 ICLR'26 的 schema-driven 方案，主张高度重叠）、NodeRAG（异构节点 + shallow PPR，结构同构）、PathRAG、Graph-R1。
2. **加相关工作讨论**：AutoSchemaKG、DIAL-KG、KARMA、TruthfulRAG、ConflictRAG、Graphusion、EDC，以及 truth discovery / knowledge fusion 这条经典线。当前参考文献在两个卖点的核心区域有明显缺口。
3. **成本-收益核算**：与 LinearRAG（零构图 token）、LazyGraphRAG（延迟 LLM）做 token/时间的帕累托前沿图。
4. **拆 ablation**：「ontology 层」「冲突消解」「多层过滤」三者的贡献单独剥离；可用 DIGIMON 的 19-operator 框架做模块级归因，说明增益不是来自「更多 LLM 调用」。
5. **借鉴更强的评测口径**：Youtu-GraphRAG 的 AnonyRAG（匿名数据集消除 LLM 参数化知识泄漏，区分 open / reject 模式）比 HotpotQA 更有说服力；其 ablation 显示 reject 模式的提升（7–14 点）普遍大于 open 模式（2–8 点），以此论证收益来自检索质量而非参数记忆。

### 需要正面回应的三个质疑

- **HyperGraphRAG 的反问**：granularity conflict 中有多少其实是二元三元组表达力不足造成的**伪冲突**？消解掉可能是丢信息而非修错误。
- **可校准性**：用 LLM 语义裁决替代可校准置信度（对比 ConflictRAG 的 Entropy-TOPSIS、CRAG-IKG 的 triple prior confidence），放弃了什么？
- **增量可行性**：新增文档意味着 schema 层可能要重新归纳（频次阈值会变）、fact 层要重跑冲突检测（新事实可能与任意已有事实冲突）、派生图要重建——**这三件都是全局操作**。若不设计增量版本，索引成本会随语料规模超线性增长。可参考 FalkorDB 的 `suggest_schema_extensions()`（只提议增量、不改动已有）与 Graphiti 的「只对语义相关的边做 LLM 判定」（用向量索引缩小候选集）。

---

## 七、持续追踪入口

- [DEEP-PolyU/Awesome-GraphRAG](https://github.com/DEEP-PolyU/Awesome-GraphRAG) —— PolyU 维护（与 LinearRAG / LogicRAG 同组），持续更新的论文与开源项目清单
- [GraphRAG-Bench](https://github.com/GraphRAG-Bench/GraphRAG-Benchmark) —— 排行榜与全流程评测
- [JayLZhou/GraphRAG (DIGIMON)](https://github.com/JayLZhou/GraphRAG) —— VLDB 2025 的统一评测框架，做模块级归因用
