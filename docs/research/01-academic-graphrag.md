# 学术界 GraphRAG 方案全景（对标 MemGraphRAG）

> 调研日期：2026-08-25。
> **核实口径**：本文出现的所有 arXiv 编号均已通过 arXiv API 逐一核对，标题与描述一致（共 54 篇，见 [核实状态](#7-核实状态明细)）。GitHub star 数与最后 push 时间为 2026-08-25 通过 GitHub API 实测。**会议录用信息（venue）部分来自第三方列表，未逐一核对官方页面，已在文中标注。**

---

## 1. 结论

MemGraphRAG 的四项技术要点，**没有一项在学界是首创**：

| MemGraphRAG 的要点 | 先行工作 | 占位程度 |
|---|---|---|
| 本体 / type-level schema 抽象层 | Youtu-GraphRAG(ICLR'26)、AutoSchemaKG、KAG、OG-RAG、DIAL-KG | **强占位** |
| 多层 / 分层记忆结构 | RAPTOR、MS-GraphRAG、KG-Retriever、SiReRAG、LinearRAG、Youtu-GraphRAG、HiRAG、LeanRAG | **完全饱和** |
| 三元组冲突检测与消解 | TruthfulRAG、ConflictRAG、KARMA、ArbGraph、DIAL-KG、Graphiti | **中等占位**，但 index-time 全局消解仍稀疏 |
| Personalized PageRank 检索 | HippoRAG、HippoRAG 2、NodeRAG | **零新颖性**（直接沿用 HippoRAG 代码底座） |

真正剩余的空间在**组合方式**：把 index-time（而非 retrieval-time）的全局冲突消解 + type-level schema 频次过滤，塞进 HippoRAG 的 PPR 管线，并让三层记忆做双向索引。

一个值得注意的调研发现：**MemGraphRAG 的 baseline 列表里没有 Youtu-GraphRAG**，而后者是 schema 维度上最直接的竞争者（见 §4）。

---

## 2. 目标方案自身的核实结果

| 项 | 内容 |
|---|---|
| 论文 | MemGraphRAG: Memory-based Multi-Agent System for Graph Retrieval-Augmented Generation |
| arXiv | [2606.00610](https://arxiv.org/abs/2606.00610)（已核实标题一致） |
| GitHub | [XMUDeepLIT/MemGraphRAG](https://github.com/XMUDeepLIT/MemGraphRAG)，MIT，203 star / 39 fork，created 2026-02-02，last push 2026-06-20 |
| 会议 | KDD 2026（README 记录 2026-05-17 接收） |
| 作者 | Wu Chuanjie, Xiang Zhishang, Tang Yunbo, Chen Zerui, Zhang Qinggang, Su Jinsong（厦门大学；Zhang Qinggang 亦为 PolyU DEEP-PolyU 系列工作作者） |

**学术血缘（已核实）**：MemGraphRAG 的作者与 **GraphRAG-Bench**（[2506.05690](https://arxiv.org/abs/2506.05690)，ICLR'26）重叠；Zhang Qinggang 同时是 **LinearRAG**（ICLR'26）与 **LogicRAG**（AAAI'26）的作者。因此它的选题（GraphRAG 为什么打不过 vanilla RAG → 图质量问题）直接承接自自家 benchmark 的结论。同一课题组的前作 **FaithfulRAG**（ACL'25）已经在做 fact-level 冲突建模，MemGraphRAG 是把它从查询期搬到索引期。

**论文使用的 baseline**：Vanilla RAG (Top-1/3/5)、KGP、G-Retriever、RAPTOR、MS-GraphRAG、LazyGraphRAG、LightRAG、HippoRAG、HippoRAG2、E2GraphRAG、GFM-RAG、LogicRAG、LinearRAG。MemGraphRAG 平均 59.25，最强 baseline 为 LinearRAG（57.15，+2.10）与 HippoRAG2（55.79，+3.46）。

---

## 3. A 组：记忆 / PPR 图传播路线（MemGraphRAG 的直系血脉）

### HippoRAG
- OSU NLP，NeurIPS 2024 · [arXiv 2405.14831](https://arxiv.org/abs/2405.14831) · [GitHub](https://github.com/OSU-NLP-Group/HippoRAG)（3,961★，push 2026-08-23）
- **机制**：模仿海马体索引理论，OpenIE 抽三元组建 **schema-less** KG，query 实体作种子跑 Personalized PageRank 做单步多跳检索。
- **最像的地方**：**MemGraphRAG 的代码底座就是它**。OpenIE + 同义边 + PPR 三件套完全继承。
- **差异**：无 schema/type 层、无冲突消解、纯 chunk 级孤立抽取——这正是 MemGraphRAG 攻击的靶子。

### HippoRAG 2 ← 最强的直接对手
- OSU NLP，ICML 2025 · [arXiv 2502.14802](https://arxiv.org/abs/2502.14802)（标题 "From RAG to Memory: Non-Parametric Continual Learning for LLMs"）
- **机制**：把 **passage 节点**引入 phrase KG（dense-sparse integration），用 LLM 做 "recognition memory" 式 triple filtering，再跑 PPR。
- **最像的地方**：**已经是「fact + passage 双层 + 同义边 + triple 过滤 + PPR」**。MemGraphRAG 的要点里除 schema 层外，几乎都能在这里找到对应物。
- **差异**：无 type-level ontology 层、无冲突消解；triple filter 是 query-time 的，MemGraphRAG 是 index-time 的全局消解。

### LinearRAG ← 性能上最强的对手
- 香港理工 DEEP-PolyU，ICLR 2026 · [arXiv 2510.10114](https://arxiv.org/abs/2510.10114) · [GitHub](https://github.com/DEEP-PolyU/LinearRAG)（538★）
- **机制**：**relation-free** 层次图 Tri-Graph（passage / sentence / entity 三层），只做轻量实体抽取 + 语义链接，**构图零 LLM token 成本**，线性扩展；检索走 local semantic bridging → global importance aggregation。
- **最像的地方**：三层图 + 实体激活 + 全局重要性聚合排 passage，与 MemGraphRAG 的三层记忆 + 种子实体 + PPR 结构高度同构。
- **差异**：LinearRAG **故意不要 relation**（认为关系抽取不稳定是噪声源），因此既无 fact 三元组层也无 schema 层。二者是对同一问题（图质量差）的两种相反解法：**一个删关系，一个修关系**。这是成本-收益对比中最关键的一条对照线。

### GFM-RAG
- 2025 · [arXiv 2502.01113](https://arxiv.org/abs/2502.01113)（venue 未核实，第三方列为 ICML 2025）
- **机制**：预训练 Graph Foundation Model（GNN），在 KG-index 上做单步多跳可微推理，跨数据集零样本迁移。
- **差异**：需训练；无 schema 层、无冲突消解。MemGraphRAG 论文中 GFM-RAG 的 recall 84.3% 但 relevance 仅 38.5%，被用作「高召回低相关」的反例。

---

## 4. B 组：本体 / schema 驱动路线（对 MemGraphRAG 威胁最大）

### Youtu-GraphRAG ← schema 维度最直接的竞争者
- 腾讯（Tencent Cloud ADP）+ Monash，**ICLR 2026** · [arXiv 2508.19855](https://arxiv.org/abs/2508.19855) · [GitHub](https://github.com/TencentCloudADP/youtu-graphrag)（1,250★，push 2026-02-26；仓库描述已确认 "[ICLR 2026]"）
- **机制**：用 graph schema `S=(S_e, S_r, S_attr)`（实体类型 / 关系类型 / 属性定义）**纵向贯通构图-索引-检索三端**；schema 约束抽取 agent 并支持自动扩展；dually-perceived community detection 建四层知识树（Attributes → Relations → Keywords → Communities）；检索端用同一 schema 做 query 分解 + 迭代反思。另提出 Anonymity Reversion 任务与 AnonyRAG 数据集缓解 LLM 参数化知识泄漏。
- **最像的地方**：**(1) type-level schema 抽象层，(2) 多层知识结构，(3) schema 贯通离线构图与在线检索**——MemGraphRAG 的核心主张在这里已被系统性实现，且是 ICLR'26 正式录用，**并已上线腾讯云 ADP 企业版**。
- **MemGraphRAG 的可辩护点**：① Youtu 是 seed schema 前置约束抽取（人给种子 + 自动扩展），MemGraphRAG 是从抽好的 fact **后置归纳 + 频次过滤**，无需人工种子；② Youtu 的四层树里没有独立的 passage 证据层，也没有 fact↔passage 的证据溯源双向索引；③ **Youtu 完全没有冲突检测与消解**；④ Youtu 检索走 community + agentic 分解，不是 PPR。
- **风险**：MemGraphRAG 的 baseline 表里不含 Youtu-GraphRAG。

### AutoSchemaKG ← 「本体归纳」新颖性的最强反例
- HKUST + 华为，ACL 2026（venue 来自子调研，未独立核对）· [arXiv 2505.23628](https://arxiv.org/abs/2505.23628) · [GitHub](https://github.com/HKUST-KnowComp/AutoSchemaKG)
- **机制**：完全不需要预定义 schema。抽 entity-entity / entity-event / event-event 三类三元组后，通过 **conceptualization** 把实体与事件归纳为 concept 节点，形成动态 schema。在 5000 万+ 文档上构建 ATLAS 系列图谱（900M+ 节点、5.9B 边），schema 与人工 schema 的语义对齐度约 92–95%。
- **关键**：**concept 节点确实参与检索**——它是图的一等公民，论文论述其作用是「连接互不相通的子图」，直接影响 PageRank 类算法的节点权重；实验把 ATLAS 接到 HippoRAG2 与 Think-on-Graph 上。
- **差异**：抽象的是**节点**（entity → concept），不是 type-level 的**schema 三元组** `(t_h, r, t_t)`；没有频次阈值晋升这个显式去噪算子；无冲突消解；目标是 web-scale 通用 KG 而非单语料 RAG 索引。

### KAG
- 蚂蚁集团 + 浙大，2024-09 · [arXiv 2409.13731](https://arxiv.org/abs/2409.13731) · [GitHub](https://github.com/OpenSPG/KAG)（9,012★，**最后 release v0.8.0 / 2025-06-27，最后 commit 2026-01-28，活跃度明显下降**）
- **机制**：LLMFriSPG 表示 + **schema-constrained 构建**，KG 与原文 chunk **互索引**，logical-form-guided 混合推理求解。
- **对比**：互索引（KG ↔ chunk）与 MemGraphRAG 的 fact-evidence grounding 是同一思想，时间早近两年。差异是 KAG 的 schema **预先定义**（这正是 MemGraphRAG 攻击的点），而 KAG 的逻辑形式求解能力 MemGraphRAG 没有。

### OG-RAG
- Microsoft，EMNLP 2025 · [arXiv 2412.15235](https://arxiv.org/abs/2412.15235)
- **机制**：用**领域 ontology** 把文档组织成超图，超边封装 ontology 锚定的概念簇，检索时取覆盖查询的最小超边集。
- **差异**：ontology 是**外部给定**的，不是从语料归纳的。

### DIAL-KG ← 与要点「schema 归纳 + 冲突消解」撞车最严重
- 2026-03 preprint（未找到会议信息）· [arXiv 2603.20059](https://arxiv.org/abs/2603.20059)
- **机制**：schema-free **增量** KG 构建闭环，由 Meta-Knowledge Base 编排三阶段：Dual-Track Extraction（三元组 + 事件）→ **Governance Adjudication**（保证事实保真性与时效性、判定新事实是补充还是替换）→ **Schema Evolution**（从验证过的知识归纳新 schema 指导下一轮）。
- **最像的地方**：「归纳 schema」+「adjudication 消解冲突」+「跨批次全局记忆（MKB ≈ Global Memory）」，是 MemGraphRAG 两个卖点的最紧密对应。
- **差异**：DIAL-KG 只做 KG 构建，不含 RAG 检索与生成链路（无 PPR、无 passage 检索评测），也没有三层记忆的检索侧用法。

### 其他
- **EDC (Extract-Define-Canonicalize)**：NUS，EMNLP 2024 · [arXiv 2404.03868](https://arxiv.org/abs/2404.03868)。open IE → LLM 为 schema 组件生成自然语言定义 → post-hoc canonicalization；另训练 Schema Retriever 以 RAG 方式召回 schema 元素回灌抽取 prompt。**「schema 由语料自动生成 + schema 本身被检索」在 2024 年就成立了**，只是服务于抽取而非下游 QA。
- **HiRAG**（EMNLP'25 Findings，[2503.10150](https://arxiv.org/abs/2503.10150)）与 **LeanRAG**：自底向上把扁平 KG 逐层聚合成抽象层并用于检索，但抽象层是摘要/聚类节点而非 schema 三元组。
- **OMD-GraphRAG**（[2603.25152](https://arxiv.org/abs/2603.25152)）：ontology-guided 抽取 + **post-hoc type checking**（校验 `type(h) ∈ dom(r)`、`type(t) ∈ range(r)`，违约丢弃），是 MemGraphRAG「ontology 级结构约束」的更严格版本。
- **HCG-RAG / Structure Over Scale**（[2607.22592](https://arxiv.org/abs/2607.22592)）：schema 约束的层次因果图作检索过滤器，节点数少 3–20 倍而效果持平。**给出了一个对 MemGraphRAG 不利的边界条件**——只在具备可发现层次因果结构的领域（如癫痫）高层组织才有优势，在文学叙事这类语料上扁平实体-关系检索反而更好。

---

## 5. C/D 组：社区摘要、层次摘要与轻量图索引

| 方案 | 出处 | 核心机制 | 与 MemGraphRAG 的关系 |
|---|---|---|---|
| **Microsoft GraphRAG** | MSR，2024-04 · [2404.16130](https://arxiv.org/abs/2404.16130) · [GitHub](https://github.com/microsoft/graphrag)（35,662★，**README 自认 maintenance mode**） | 实体关系 KG → Leiden 层次聚类 → 自底向上预生成 community summary；Local/Global/DRIFT/Basic 四种检索 | 「多层抽象 + 层间上卷」的思想源头，但抽象层是**自然语言 community summary**，不是形式化 schema 三元组；无冲突消解、无 PPR |
| **LazyGraphRAG** | MSR 博客，2024-11（**无 arXiv 论文，无开源实现**） | 索引期只做名词短语抽取 + 概念共现图，把 LLM 成本挪到 query 时 | 同样攻击「索引期 LLM 成本高 + 噪声大」，但解法是**少用 LLM**，MemGraphRAG 是**多用 LLM 做冲突消解**，方向相反 |
| **RAPTOR** | Stanford，ICLR 2024 · [2401.18059](https://arxiv.org/abs/2401.18059) | 递归 embed → cluster → summarize 建摘要树 | 层次记忆 + 多粒度抽象检索的经典范式；无图无三元组无 schema |
| **KG-Retriever** | 2024-12 · [2412.05547](https://arxiv.org/abs/2412.05547) | hierarchical index graph，知识层与文档层跨层连接 | 「知识层 + 文档层跨层索引」与 fact↔passage 双向索引概念一致 |
| **SiReRAG** | 2024-12 · [2412.06206](https://arxiv.org/abs/2412.06206) | 显式建模 similarity 与 relatedness 双层次树 | 多棵异构层次结构并存 + 跨层检索 |
| **LightRAG** | HKUDS，EMNLP 2025 · [2410.05779](https://arxiv.org/abs/2410.05779) · [GitHub](https://github.com/HKUDS/LightRAG)（**39,147★，已超过 microsoft/graphrag**） | KG + vector 双层，**dual-level retrieval**（low-level 具体实体 / high-level 抽象概念关键词），带增量更新 | dual-level 的「具体 vs 抽象」二分与 fact vs schema 动机相同，但 high-level 是 LLM 生成的**关键词**而非 schema 三元组 |
| **E2GraphRAG** | 华东师大 + 中国宝武 · [2505.24226](https://arxiv.org/abs/2505.24226) | SpaCy 快速抽实体 + LLM 摘要树，entity↔chunk **双向索引**，按 query 自适应选 local/global | **「bidirectional index」这个词与 MemGraphRAG 直接撞车**，但只在 entity↔chunk 之间 |
| **PathRAG** | AAAI-26 · [2502.14902](https://arxiv.org/abs/2502.14902) | **flow-based 剪枝**检索关键关系路径 | 同样在做图元素剪枝；**未被 MemGraphRAG 列为 baseline** |
| **NodeRAG** | 2025-04 · [2504.11544](https://arxiv.org/abs/2504.11544) | 7 类**异构节点**（entity/relationship/semantic unit/attribute/high-level element/text…）+ **shallow PPR** + 双阶段检索 | **异构节点图 + PPR 与 type/entity/passage 三类节点 + PPR 高度同构**；"high-level element" 节点部分承担抽象层角色。**未被列为 baseline，是可被质疑的缺口** |
| **HyperGraphRAG** | 2025-03 · [2503.21322](https://arxiv.org/abs/2503.21322) | 用**超图（n-ary relation）**替代二元三元组 | 直接挑战「(h,r,t) 二元三元组」这一基本假设：**granularity 冲突中有多少其实是二元表示力不足造成的伪冲突？消解掉可能是丢信息而非修错误。** |

---

## 6. E/F 组：冲突消解与 Agentic 路线

### 冲突消解（对 MemGraphRAG 要点③ 威胁最大）

| 方案 | 出处 | 机制 | 与 MemGraphRAG 的关键差异 |
|---|---|---|---|
| **TruthfulRAG** | AAAI 2026 · [2511.10375](https://arxiv.org/abs/2511.10375) | 自称首个用 KG 解决 **factual-level** 知识冲突的 RAG 框架；抽三元组建 KG → query-based graph retrieval → **熵过滤定位冲突元素**并消解 | 处理的是 **context vs LLM 参数知识**的冲突，且在 **retrieval-time** 做；MemGraphRAG 处理**语料内部三元组之间**的冲突，在 **index-time** 做。这是最实质的差异点 |
| **KARMA** | NeurIPS 2025 spotlight（venue 来自子调研）· [2502.06472](https://arxiv.org/abs/2502.06472) | 九个协作智能体覆盖实体发现、关系抽取、**schema 对齐**、**冲突消解**；Conflict Resolution Agent 用 LLM 辩论 + 证据聚合，分类 agree/contradict 后决定 discard/flag/integrate。报告**冲突边减少 18.6%** | **多 agent 分工（抽取/对齐/冲突消解）的架构与 MemGraphRAG 几乎是同一设计模式**。差异：面向既有领域 KG 增量补充，schema 是给定的，不评测下游 QA |
| **ConflictRAG** | 2026-05 · [2605.17301](https://arxiv.org/abs/2605.17301) | 两阶段检测（MLP 分类器分 no-conflict/factual/temporal/opinion + 选择性 LLM 精化，省 62% API 成本，准确率 90.8%）；**type-adaptive 消解**，factual 用 Entropy-TOPSIS 五准则决策 | **「冲突分型 + 按型施策」这个核心结构已完整实现**。差异：文档级、查询期、不落地成图。反而其可校准置信度与显式权重比纯 LLM 裁决更可解释 |
| **ArbGraph** | 2026-04 · [2604.18362](https://arxiv.org/abs/2604.18362) | arbitrate-first generate-later：拆 atomic claims → 建 **Evidence Graph（边集显式分支持 `E_sup` / 矛盾 `E_con`）** → 迭代 credibility 仲裁 | **「在冲突结构上做群体级仲裁」与 MemGraphRAG 的「对冲突连通分量整体消解」高度同构** |
| **Graphusion** | 2024 · [2407.10794](https://arxiv.org/abs/2407.10794) | 零样本 KGC 三步，fusion 模块做 entity merging + **conflict resolution** + novel triplet discovery | **2024 年就已在 LLM KGC 里做「全局融合裁决」**。粒度较粗，不分冲突类型，不回取原文 |
| **T-GRAG** | 2025-08 · [2508.01680](https://arxiv.org/abs/2508.01680) | 标题即「Resolving Temporal Conflicts and Redundancy」：时序 KG + 查询分解 + **三层交互检索器** | **「temporal conflict + redundancy」在 GraphRAG 语境下被显式命名并处理，早于 MemGraphRAG 10 个月**，结构上也是三层检索 |
| **Graphiti / Zep** | Zep AI · [2501.13956](https://arxiv.org/abs/2501.13956) · [GitHub](https://github.com/getzep/graphiti)（30,268★） | **bi-temporal** 时序 KG，矛盾时给旧边打失效时间戳（`invalid_at`/`expired_at`）而非删除，支持 point-in-time 查询 | temporal conflict 的最强 prior art，**建模上更严谨**。合理的质疑是：把时间冲突当作要「消解」的噪声而不是要「建模」的双时间线，是一种信息损失 |

### Agentic / RL / 迭代推理（与 MemGraphRAG 的在线检索形成对照）

| 方案 | 出处 | 与 MemGraphRAG 关系 |
|---|---|---|
| **ToG / ToG-2** | ICLR 2024 / ICLR 2025 · [2307.07697](https://arxiv.org/abs/2307.07697) / [2407.10805](https://arxiv.org/abs/2407.10805) | ToG-2 的「用 passage 作为 fact 的证据上下文」双向绑定与 fact-evidence grounding 同源，但在 query 时迭代，MemGraphRAG 在构图时固化 |
| **Graph-R1** | 2025-07 · [2507.21892](https://arxiv.org/abs/2507.21892) | 用端到端 RL（GRPO）优化「think-retrieve-rethink-generate」。提升的是**检索策略学习**，与 MemGraphRAG 的**索引质量提升**互补而非竞争；**未被列为 baseline** |
| **LogicRAG** | PolyU，AAAI 2026 · [2508.06105](https://arxiv.org/abs/2508.06105) | **完全不要预建图**：推理时把 query 拆成子问题 DAG。直接否定「离线建图」这条路线的必要性；已是 baseline（52.61） |
| **StructRAG** | ICLR 2025（venue 未核实）· [2410.08815](https://arxiv.org/abs/2410.08815) | inference-time 按任务动态选最优结构。与 MemGraphRAG 相反——认为最优结构应 query 时决定而非离线固化 |

---

## 7. 四维能力矩阵

✅ 明确具备且是论文核心贡献 · 🟡 部分具备/形式不同/非核心 · ❌ 不具备 · — 不适用

| 方案 | (a) 本体/type 抽象层 | (b) 多层记忆 | (c) 三元组冲突消解 | (d) PPR/图传播 |
|---|:--:|:--:|:--:|:--:|
| **MemGraphRAG** | ✅ ontology 层 + 频次过滤 | ✅ schema/fact/passage 三层双向索引 | ✅ mutual/temporal/granularity + 连通分量消解 | ✅ PPR |
| HippoRAG | ❌ | ❌ | ❌ | ✅ |
| **HippoRAG 2** | ❌ | 🟡 phrase + passage 混合图 | 🟡 query-time triple filtering | ✅ |
| **LinearRAG** | ❌（刻意 relation-free） | ✅ Tri-Graph 三层 | ❌ | 🟡 global importance aggregation |
| GFM-RAG | ❌ | ❌ | ❌ | ✅ GNN 消息传递 |
| MS GraphRAG | 🟡 community summary | ✅ Leiden 社区层级 | ❌ | ❌ |
| LazyGraphRAG | ❌ | 🟡 概念共现图 + 社区 | ❌ | ❌ |
| RAPTOR | ❌ | ✅ 递归摘要树 | ❌ | ❌ |
| KG-Retriever | ❌ | ✅ 知识层 + 文档层 | ❌ | ❌ |
| SiReRAG | ❌ | ✅ 双层次树 | ❌ | ❌ |
| LightRAG | 🟡 high-level 关键词 | 🟡 dual-level | ❌ | ❌ |
| E2GraphRAG | ❌ | ✅ 摘要树 + 双向索引 | ❌ | ❌ |
| PathRAG | ❌ | ❌ | ❌ | 🟡 flow-based 剪枝 |
| **NodeRAG** | 🟡 异构节点类型 | ✅ 异构多类型节点图 | ❌ | ✅ shallow PPR |
| **Youtu-GraphRAG** | ✅ **贯通构图/索引/检索** | ✅ **四层知识树** | ❌ | ❌ |
| **AutoSchemaKG** | ✅ **自主 schema induction** | 🟡 entity/event/concept | ❌ | ❌ |
| KAG | ✅ schema-constrained | ✅ KG↔chunk 互索引 | 🟡 语义对齐消歧 | ❌ |
| OG-RAG | ✅ 领域 ontology 超图 | 🟡 超边概念簇 | ❌ | ❌ |
| HiRAG / LeanRAG | 🟡 摘要抽象层 | ✅ 递归层次 | ❌ | ❌ |
| **DIAL-KG** | ✅ **schema induction + evolution** | ✅ MKB + KG 双层 | ✅ **Governance Adjudication** | — |
| **TruthfulRAG** | ❌ | ❌ | ✅ **三元组级 + 熵过滤** | 🟡 |
| **ConflictRAG** | ❌ | ❌ | ✅ **两阶段 + 分型消解** | ❌ |
| **KARMA** | ✅ schema 对齐 agent | ❌ | ✅ **专职冲突消解 agent** | ❌ |
| **ArbGraph** | ❌ | ❌ | ✅ 支持/矛盾边 + 群体仲裁 | 🟡 |
| **T-GRAG** | ❌ | ✅ 三层交互检索 | ✅ 时序冲突 + 冗余 | ❌ |
| Graphiti / Zep | ❌ | 🟡 episodic/semantic/community | ✅ **temporal edge invalidation** | ❌ |
| Graph-R1 / LogicRAG | ❌ | ❌ | ❌ | 🟡 |
| HyperGraphRAG | ❌ | ❌ | ❌ | 🟡 超图传播 |

---

## 8. 综述与 benchmark（评测锚点）

| 名称 | 出处 | 说明 |
|---|---|---|
| **Graph RAG: A Survey** | [2408.08921](https://arxiv.org/abs/2408.08921) | PKU+ZJU+蚂蚁 等；提出 G-Indexing / G-Retrieval / G-Generation 三阶段范式 |
| **Awesome-GraphRAG survey** | [2501.13958](https://arxiv.org/abs/2501.13958) · [GitHub](https://github.com/DEEP-PolyU/Awesome-GraphRAG) | PolyU DEEP-PolyU 出品（与 LinearRAG/LogicRAG 同组），**持续追踪的最佳入口** |
| **GraphRAG-Bench** | ICLR 2026 · [2506.05690](https://arxiv.org/abs/2506.05690)（标题 "When to use Graphs in RAG"） | 四层任务 + 全流程评测。**关键结论：GraphRAG 在简单事实检索上打不过带 reranker 的 vanilla RAG（49.29 vs 60.92），只在复杂多跳上有优势。** MemGraphRAG 的 G-Medical/G-Novel 实验来自这里，且作者重叠 |
| **DIGIMON / 统一框架** | VLDB 2025 · [2503.04338](https://arxiv.org/abs/2503.04338) · [GitHub](https://github.com/JayLZhou/GraphRAG) | 把 graph-based RAG 归纳为四阶段 + **19 个 Operator 配置**，同设置下比较 12 个代表方法。**做 ablation 与模块化归因时最有价值的框架** |
| **LLM-empowered KGC survey** | [2510.20345](https://arxiv.org/abs/2510.20345) | §3.2 专设 "Bottom-up Ontology Schema Construction" 一节，把「从数据自动归纳 schema」作为**已命名的独立范式**梳理（GraphRAG/OntoRAG → EDC → AdaKGC → AutoSchemaKG）。**这是「新颖性主张」最难绕过的一篇** |
| **Uncertainty Management in KG Construction** | [2405.16929](https://arxiv.org/abs/2405.16929) | 2024-05 就把 KG 构建冲突分成 **duplicates / granularity / contradictions**（timeliness 归入 contradictory），并给出「保留更具体者 + provenance + confidence」的消解策略。**与 MemGraphRAG 的冲突分类基本同构** |
| **Knowledge Conflicts for LLMs: A Survey** | EMNLP 2024 · [2403.08319](https://arxiv.org/abs/2403.08319) | context-memory / inter-context / intra-memory 三分类。MemGraphRAG 处理的是纯 **inter-context** 冲突 |
| **In Defense of RAG (OP-RAG)** | [2409.01666](https://arxiv.org/abs/2409.01666) | order-preserve RAG 用更少 token 打败 long-context LLM。「简单 baseline 也很强」的必要对照 |
| **Graph-based Agent Memory 综述** | [2602.05665](https://arxiv.org/abs/2602.05665) | 图结构 agent memory 的分类学，对 MemGraphRAG 的「memory」叙事定位有参考价值 |

---

## 9. 评估建议

### 可辩护的新颖点（按强度排序）

1. **index-time、语料内部、带类型学分类的全局三元组冲突消解**。已核实文献中没有完全对应物：TruthfulRAG/ConflictRAG/ArbGraph 是 retrieval-time 且不建持久图；DIAL-KG 做构建期 adjudication 但只判「补充 vs 替换」+ 时效，没有 mutual/granularity 的语义分类与连通分量级批量消解；KARMA 有冲突 agent 但无三分类与证据溯源。
2. **schema→fact→passage 三层双向索引的耦合**。分层不新，但「抽象 schema 与原文证据在同一记忆里双向可达、且用于冲突裁决」这个闭环较少见。Youtu-GraphRAG 有 schema 无 passage 证据层；LinearRAG 有 passage 无 schema；KAG 有互索引但无 type-level 抽象。
3. **无结构候选时回退 vanilla RAG 的 fallback**。这是对 GraphRAG-Bench 结论的直接工程回应。

### 最可能被审稿人攻击的地方

1. **Youtu-GraphRAG 缺席 baseline**（同为 ICLR'26 的 schema-driven 方案，主张高度重叠）——最需要补的对比实验。
2. **AutoSchemaKG 与 DIAL-KG 缺席相关工作**（自动 schema 归纳、构建期 adjudication + schema evolution 的代表作）。
3. **NodeRAG 缺席 baseline**（异构节点 + shallow PPR，结构同构）。
4. **PPR 无贡献**：检索侧完全继承 HippoRAG，检索创新只剩 multi-layer memory filtering 这一层，需 ablation 单独证明。
5. **性能增量偏薄**：相对 LinearRAG 仅 +2.10，而 LinearRAG 是**零 LLM 构图成本**的方案。三 agent 冲突消解显然大幅增加索引期 LLM 调用，**成本-收益比需要与 LinearRAG 直接对比**。
6. **HyperGraphRAG 的反问**：granularity conflict 中有多少其实是二元三元组表达力不足造成的伪冲突？
7. **取舍质疑**：用 LLM 语义裁决替代可校准置信度（对比 ConflictRAG 的 Entropy-TOPSIS）、用「消解时间冲突」替代「建模双时间线」（对比 Graphiti）——两处都是信息损失更大的选择，都需要辩护。

### 建议补做

- 加 baseline：Youtu-GraphRAG、NodeRAG、PathRAG、Graph-R1。
- 加相关工作讨论：AutoSchemaKG、DIAL-KG、TruthfulRAG、KARMA、Graphusion、EDC，以及 truth discovery / knowledge fusion 这条经典线。
- 拆 ablation：「ontology 层」「冲突消解」「多层过滤」三者对最终指标的贡献单独剥离。
- 用 DIGIMON 的 19-operator 框架做模块级归因，说明增益不是来自「更多 LLM 调用」。
- 索引成本帕累托前沿图：与 LinearRAG（零构图 token）、LazyGraphRAG（延迟 LLM）对比 token/时间。
- 借鉴 Youtu-GraphRAG 的 AnonyRAG 评测口径（匿名数据集消除参数化知识泄漏，区分 open/reject 模式），比 HotpotQA 更有说服力。

---

## 10. 核实状态明细

**已通过 arXiv API 逐一核对编号与标题（54 篇）**：2606.00610、2405.14831、2502.14802、2510.10114、2502.01113、2404.16130、2401.18059、2412.05547、2412.06206、2410.05779、2505.24226、2502.14902、2504.11544、2503.21322、2503.10150、2508.19855、2505.23628、2409.13731、2412.15235、2404.03868、2603.20059、2603.25152、2607.22592、2511.10375、2502.06472、2605.17301、2604.18362、2608.07933、2407.10794、2508.01680、2510.13590、2501.13956、2307.07697、2407.10805、2410.08815、2507.21892、2508.06105、2506.05690、2503.04338、2408.08921、2501.13958、2510.20345、2405.16929、2403.08319、2409.01666、2602.05665、2409.03284、2410.02811、2411.17388、2406.13805 等。

**已通过 GitHub API 实测**：star 数、最后 push 时间、归档状态（见 [04-industry-landscape.md 附录 A](./04-industry-landscape.md)）。microsoft/graphrag 的 "maintenance mode" 声明已从 README 原文核对。

**venue 未独立核对（来自子调研或第三方列表）**：GFM-RAG(ICML'25)、SiReRAG(ICLR'25)、NodeRAG、HyperGraphRAG、KG-Retriever、StructRAG(ICLR'25)、AutoSchemaKG(ACL'26)、KARMA(NeurIPS'25 spotlight)、Graph-R1(ICML'26)。

**仅摘要级核实，谨慎引用**：OMD-GraphRAG(2603.25152)、ArbGraph(2604.18362)、EvoTrustRAG(2608.07933)、DIAL-KG(2603.20059)、HCG-RAG(2607.22592)、Graph-based Agent Memory 综述(2602.05665)——均为 2026 年 preprint，未深入核实实验设置与代码。

**明确的缺口**：
- **LazyGraphRAG 没有 arXiv 论文**，只有 MSR 博客 + 微软产品内的 Preview 实现（详见 [04-industry-landscape.md](./04-industry-landscape.md) §1.2 与附录 C）。
- **未找到「schema/fact/passage 三层记忆 + 双向索引」的完全同名同构先例**——这是文献层面最干净的空位；但 Youtu-GraphRAG 的四层树与 LinearRAG 的 Tri-Graph 在功能上已覆盖其中大部分作用。
