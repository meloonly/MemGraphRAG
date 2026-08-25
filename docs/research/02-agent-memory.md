# 「记忆层 / Agent Memory」方案与产品调研（对比 MemGraphRAG）

> 总览与结论见 [README.md](./README.md)。
> 调研日期：2026-08-25。所有 GitHub star 数、`pushedAt` 活跃度均为该日通过 GitHub API 实测。
> 凡未能找到一手来源的条目，均明确标注「未找到可靠来源」或「仅见二手来源」。

---

## 0. TL;DR：五条核心结论

1. **MemGraphRAG 与市面上绝大多数「memory 产品」不在同一个赛道。** MemGraphRAG 的论文（[arXiv:2606.00610](https://arxiv.org/abs/2606.00610)）在 HotpotQA / 2WikiMultiHopQA / MuSiQue / GraphRAG-Bench(Medical, Novel) 上评测，baseline 是 Vanilla RAG、MS-GraphRAG、LightRAG、HippoRAG、HippoRAG 2、GFM-RAG —— **没有任何一个 agent memory 系统**。而 Mem0 / Zep / MemoryOS / MIRIX / A-MEM / SECOM 全部在 LOCOMO / LongMemEval 这类**多会话对话**基准上评测。两个阵营的评测集**零重叠**。

2. **真正有「分层记忆」的不到一半，而且分层轴不同。** MemGraphRAG 沿**抽象度**（type → instance → text）分层；Zep/Graphiti 也沿抽象度分层（episode → entity/fact → community），是**唯一在结构上高度同构**的方案；MemGPT/Letta、MemoryOS、MemoryBank、HEMA 沿**时效/容量**分层（in-context vs 外存、STM/MTM/LPM）；MIRIX 是**并列的六种记忆类型**而非层级；MemOS 沿**表示形式**分层（plaintext / activation / parametric）。

3. **有「type-level schema/本体层」的极少，且全部是「用户预先给定」而非「从事实归纳」。** cognee（OWL/RDF ontology resolver）、Graphiti（Pydantic 自定义 entity/edge types）、Memobase（profile topic/sub_topic 槽位）、Papr Cloud（custom ontology）有 schema，但都是 prescribed。**「按频次从事实三元组归纳本体 + 用本体反过来过滤事实」这条 MemGraphRAG 的核心机制，在本次调研的全部方案中未找到对应实现。** 尤其注意：MemGraphRAG 直接继承的 HippoRAG / HippoRAG 2 明确自称 **schema-less**。

4. **冲突处理普遍存在，但都是「两条记忆之间的局部裁决」，没有「回到原文 passage 取证」。** Mem0 的 ADD/UPDATE/DELETE/NOOP、Mem0^g 的 relation 标记失效、Graphiti 的 `invalid_at`/`expired_at` 双时间轴失效、Vertex AI Memory Bank 的 consolidation、AgentCore Memory 的 Consolidation step —— 证据来源都是**新旧记忆本身 + 时间戳**。MemGraphRAG 的 `A_res` 使用 `M_pas`（原文 passage 层）作为裁决证据，并且区分 mutual / temporal / granularity 三类冲突，这个组合是差异点。

5. **只有 4 家真正算「潜在竞品」，其余是「名字像」。** 见 §5.4。

---

## 1. 参照系：MemGraphRAG 的已核实事实

| 项 | 内容 | 来源 |
|---|---|---|
| 机构 | 厦门大学 XMU DeepLIT（Wu Chuanjie, Xiang Zhishang, Tang Yunbo, Chen Zerui, Zhang Qinggang, Su Jinsong） | [README](https://github.com/XMUDeepLIT/MemGraphRAG) |
| 会议 | KDD 2026（README 记录 2026-05-17 accepted） | 同上 |
| 论文 | [arXiv:2606.00610](https://arxiv.org/abs/2606.00610) | 已核实正文可访问 |
| 仓库 | [XMUDeepLIT/MemGraphRAG](https://github.com/XMUDeepLIT/MemGraphRAG)，MIT，203 stars，created 2026-02-02，last push 2026-06-20 | GitHub API |
| 三层记忆 | Ontology Layer `M_ont`（schema + 抽取频次）/ Fact Layer `M_fac` / Passage Layer `M_pas` | 论文 §4.1 |
| 层间索引 | 「schema-instance alignment」+「fact-evidence grounding」两条**双向**关联 | 论文 §4.1 |
| Schema 过滤 | 候选 schema 仅当 `Freq(s) ≥ τ` 才升级为 stable schema，只有对齐 stable schema 的 fact 才激活 | 论文 §4.2.1 |
| 冲突 | 三类：Mutually Exclusive / Temporal / Granularity；`A_det` 检测，`A_res` 用 `M_ont` 的 schema 约束 + `M_pas` 的历史证据裁决 | 论文 Fig.3、§4.1、§4.2.2 |
| 检索 | 多层记忆召回 → structure-aware 节点初始化 → Personalized PageRank（λ=0.5）→ top-K passages 交 LLM | 论文 §4.3 |
| 评测集 | HotpotQA、2WikiMultiHopQA、MuSiQue（各 1000 题）、G-Bench(Medical)、G-Bench(Novel) | 论文 §5 |
| 血缘 | README 明确「builds upon HippoRAG」 | README Acknowledgements |

**关键定性**：这是一个**静态语料上的离线索引质量改进方案**。它的「memory」指的是**构图期跨 chunk 的全局共享状态**，用来对抗 chunk 级孤立抽取带来的主题无关 / 逻辑冲突 / 结构碎片。它不处理用户、不处理会话、不处理增量写入的时效性。

---

## 2. 分组清单

### 2.1 A 组：商业化「记忆层」平台（真正把 memory 当产品卖）

#### Mem0 / Mem0^g

| 项 | 内容 |
|---|---|
| 机构 | Mem0（SF，YC 出身；Taranjeet Singh、Deshraj Yadav） |
| 融资 | $24M（Seed 由 Kindred Ventures 领投，Series A 由 Basis Set Ventures 领投，Peak XV / GitHub Fund / YC 参与），2025-10-28 — [公司博客](https://mem0.ai/series-a)、[TechCrunch](https://techcrunch.com/2025/10/28/mem0-raises-24m-from-yc-peak-xv-and-basis-set-to-build-the-memory-layer-for-ai-apps/) |
| 开源 | Apache-2.0，[mem0ai/mem0](https://github.com/mem0ai/mem0)，**63,968 stars**，last push 2026-08-24（高度活跃）+ 商业云 |
| 论文 | [arXiv:2504.19413](https://arxiv.org/abs/2504.19413) |

**核心机制**（论文 §2、Algorithm 1）：
- **Extraction phase**：取一对消息 + 前 m=10 条消息的上下文，LLM 抽出显著事实集 Ω。
- **Update phase**：对每条候选事实，向量召回 top s=10 条相似记忆，通过 **tool call** 让 LLM 自己选 `ADD` / `UPDATE` / `DELETE` / `NOOP`（`DELETE` = 被新信息否证）。
- **Mem0^g**：entity extractor（抽实体**及其类型**）+ relationship generator（生成 `lives_in` / `prefers` 这类带标签的三元组）→ Neo4j。写入时按嵌入相似度阈值 t 匹配已有节点；**「conflict detection mechanism」+「LLM-based update resolver」判定旧关系是否 obsolete，标记为 invalid 而非物理删除，以支持 temporal reasoning**（论文原文）。检索用双路：entity-centric 子图展开 + semantic triplet 相似度。

**是否分层**：❌ 不是层级结构。base Mem0 是**单层**的自然语言记忆集合；Mem0^g 是单层的 entity-relation 图。论文自己也只说 "graph-based memory representations"。
**是否有 schema 层**：⚠️ 只有 **entity typing**（实体带类型），**没有 type-level 的关系模式**，也没有本体归纳/频次过滤。这是与 MemGraphRAG 的 schema 层最容易被混淆的一点，但性质不同：Mem0 的类型是节点属性，MemGraphRAG 的 schema 是可被检索、可被用作过滤器和裁决依据的独立一层。
**是否处理冲突**：✅ 且是三种范式中最接近 MemGraphRAG 的一种（有显式的 detect + resolve 分工、有 invalidate 而非 delete）。
**与 MemGraphRAG 差异**：证据面不同 —— Mem0^g 的 resolver 只看「新三元组 vs 语义相似的旧三元组」，MemGraphRAG 的 `A_res` 还能回溯 `M_pas` 的原文 passage；冲突分类不同（Mem0 无 granularity 冲突概念）；检索不同（Mem0 无 PPR 图传播）；场景不同（会话流 vs 静态语料）。

**OpenMemory 澄清（重要，容易踩坑）**：早期的 OpenMemory 位于 mem0 monorepo 的 `openmemory/` 目录，现已 **sunset**，官方指向 `server/` 目录的 Mem0 self-hosted server（[README 声明](https://github.com/mem0ai/mem0/blob/3e6ab394/openmemory/README.md)）。而**今天的 [mem0ai/openmemory](https://github.com/mem0ai/openmemory) 是一个完全不同的项目** —— created 2026-07-06，31 stars，MIT，是「在 Claude Code / Codex / OpenCode 之间迁移编码会话的 CLI/TUI」，与记忆层无关。同时 `mem0ai/mem0-mcp` 据[二手来源](https://contextbolt.com/blog/mem0-mcp/)已于 2026-03 归档（未从一手 API 核实归档状态）。

---

#### Zep / Graphiti ★ 结构上最像 MemGraphRAG

| 项 | 内容 |
|---|---|
| 机构 | Zep AI（[getzep.com](https://www.getzep.com)） |
| 开源 | Graphiti：Apache-2.0，[getzep/graphiti](https://github.com/getzep/graphiti)，**30,268 stars**，last push 2026-08-21（活跃） |
| 状态变更 | **Zep Community Edition 已于 2025-04-02 停止维护**，代码移入 `legacy/`；开源力量全部集中到 Graphiti — [官方公告](https://blog.getzep.com/announcing-a-new-direction-for-zeps-open-source-strategy/)、[官方 FAQ](https://help.getzep.com/faq)。自托管只有「Graphiti + 自备 Neo4j/FalkorDB」或企业 BYOC 两条路 |
| 论文 | [arXiv:2501.13956](https://arxiv.org/abs/2501.13956) |

**核心机制 —— 这是本次调研中与 MemGraphRAG 同构度最高的一项**：

论文 §3.1 原文：*"This graph comprises **three hierarchical tiers of subgraphs**: an episode subgraph, a semantic entity subgraph, and a community subgraph."*

| Graphiti | MemGraphRAG | 对应关系 |
|---|---|---|
| Episode subgraph `G_e`（raw messages/text/JSON，**non-lossy data store**） | Passage Layer `M_pas`（原文 chunk） | ✅ 同为「原始证据层」 |
| Semantic Entity subgraph `G_s`（实体节点 + fact 边） | Fact Layer `M_fac`（事实三元组） | ✅ 同为「事实层」 |
| Community subgraph `G_c`（强连通实体簇 + 高层摘要，label propagation 聚类） | Ontology Layer `M_ont`（type-level schema） | ⚠️ **位置对应，性质不同** |

更值得注意的两点：
- 论文 §3.1：*"Episodes and their derived semantic edges maintain **bidirectional indices** ... enabling both forward and backward traversal: semantic artifacts can be traced to their sources for citation or quotation, while episodes can quickly retrieve their relevant entities and facts."* —— 与 MemGraphRAG 的「fact-evidence grounding 双向关联」几乎是同一个设计。
- 论文 §3.1 自述：*"The resulting hierarchical organization—from episodes to facts to entities to communities—extends existing hierarchical RAG strategies."*

**bi-temporal / edge invalidation**：每条边带 4 个时间戳 —— `t_valid`/`t_invalid`（真实世界有效区间）与 `t'_created`/`t'_expired`（系统事务时间）。新边到达时，*"The system employs an LLM to compare new edges against semantically related existing edges to identify potential contradictions. When the system identifies temporally overlapping contradictions, it invalidates the affected edges by setting their `t_invalid` to the `t_valid` of the invalidating edge."*（论文 §3.2）实现位置见[官方文档](https://getzep-graphiti.mintlify.app/concepts/temporal-model)指向 `graphiti_core/utils/maintenance/edge_operations.py`。

**是否分层**：✅ 真三层，且是**抽象度轴**。
**是否有 schema 层**：⚠️ **有类型系统但不是独立的一层**。Graphiti README 明确宣传 *"Prescribed & Learned Ontology: Define entity and edge types upfront via Pydantic models (prescribed), or let structure emerge from your data (learned)"*，`getzep/zep` 仓库也有 `ontology/`（Default ontology definitions）目录。但这是**开发者预先声明的 Pydantic 类型约束**，不是像 `M_ont` 那样从事实按频次归纳出来、并参与检索和冲突裁决的一层。README 宣称的 "learned ontology" 未在论文中找到对应的算法描述 —— **该宣传语的具体实现未找到可靠一手技术来源**。
**是否处理冲突**：✅ 且是全场最完整的时效性建模（point-in-time 查询 + 保留历史）。
**与 MemGraphRAG 差异**：
- 最高层含义不同：community = **实体聚类 + 自然语言摘要**（bottom-up 聚类）；`M_ont` = **type-level 关系模式**（`(person, born_in, country)` 这样的逻辑约束，可用于结构性过滤）。MemGraphRAG 论文本身就批评「bottom-up clustering-based community summarization ... remain susceptible to error propagation」，正是指 Graphiti 借鉴的 MS-GraphRAG 那一路。
- 冲突范围不同：Graphiti 只处理**时间重叠的矛盾**（temporal contradiction），MemGraphRAG 还处理 mutual exclusion 和 granularity 不一致。
- 检索不同：Graphiti 用 cosine + BM25 + BFS 三路混合 + reranking；MemGraphRAG 用 PPR。
- 增量性不同：Graphiti 天生增量、无需批量重算；MemGraphRAG 是离线构图。
- 场景不同：Graphiti 面向「每用户一张小图、百万张图」的运行时；MemGraphRAG 面向「一个语料一张大图」的离线索引。

---

#### Letta（前 MemGPT）

| 项 | 内容 |
|---|---|
| 机构 | Letta（[letta.com](https://www.letta.com)，Charles Packer / Sarah Wooders，UC Berkeley 出身）。TechCrunch 提到「Felicis-backed Letta」；**具体融资金额未从一手来源核实** |
| 开源 | Apache-2.0，[letta-ai/letta](https://github.com/letta-ai/letta)，**24,416 stars**，last push 2026-08-23（活跃）。`cpacker/MemGPT` 已 301 重定向到 `letta-ai/letta` |
| 论文 | MemGPT: [arXiv:2310.08560](https://arxiv.org/abs/2310.08560) |

**核心机制**：OS 虚拟内存类比。
- **Main context**（in-prompt，= RAM）三段：`system instructions`（只读）/ `working context`（定长可读写文本块，存关键事实、偏好、persona）/ `FIFO queue`（滚动消息历史，首位放被逐出消息的递归摘要）。
- **External context**（out-of-prompt，= disk）：`recall storage`（消息库）+ `archival storage`（文档库）。
- LLM 通过 function call **自己**在两级之间搬运数据。
- Letta 今天的产品化形态：**memory blocks**（带 label / description / 字符上限、持久化到 DB、有 `block_id`、可 `read_only`、**可多 agent 共享**）+ archival/recall memory + **sleep-time agents**（后台 agent 异步整理主 agent 的 memory blocks，见 [sleep-time compute](https://www.letta.com/blog/sleep-time-compute/)）。

**是否分层**：✅ 两级（in-context / out-of-context），是**容量/时效轴**的层级，不是抽象度轴。
**是否有 schema 层**：❌ memory block 的 `label` 是自由字符串标签，不构成类型系统。
**是否处理冲突**：⚠️ 间接。靠 agent 自己重写 memory block（`memory_rethink` 等工具）或 sleep-time agent 整理，**没有显式的冲突检测/裁决算法**。
**与 MemGraphRAG 差异**：几乎正交。Letta 是 **agent 运行时**（状态、工具、身份持久化），完全没有图结构、三元组、本体，也不做语料索引。

---

#### cognee ★ 唯一有真本体（OWL/RDF）的开源记忆方案

| 项 | 内容 |
|---|---|
| 机构 | topoteretes / cognee（[cognee.ai](https://www.cognee.ai)）。融资：某聚合站列 $9.09M，**未找到一手来源，不采信** |
| 开源 | Apache-2.0，[topoteretes/cognee](https://github.com/topoteretes/cognee)，**30,238 stars**，last push 2026-08-24（高度活跃） |
| 论文 | **未找到同行评审论文**（属工程产品，非学术方案） |

**核心机制**：ECL（Extract → Cognify → Load）流水线，API 为 `add()` / `cognify()` / `search()` / `memify()`。
`cognify()` 内部：classify_documents → extract_chunks → **extract_graph_from_data**（LLM 抽实体/关系）→ summarize_text → add_data_points（同时写图库 + 向量库 + 关系库）。

**是否分层**：⚠️ 有「chunk / DataPoint 节点 / summary」多种物件与多种 `SearchType`（`GRAPH_COMPLETION`、`RAG_COMPLETION`、`CHUNKS`、`SUMMARIES`、`CYPHER`、`TEMPORAL` …），但**没有论文级的显式三层定义**，更像多存储后端的并列视图。
**是否有 schema 层**：✅ **是本次调研里最强的一个**，但方向与 MemGraphRAG 相反：
- `graph_model: BaseModel`（默认 `KnowledgeGraph`）可换成自定义 Pydantic 模型来**约束 LLM 的抽取 schema**（[cognify 文档](https://docs.cognee.ai/python-api/cognify)）。
- 支持通过 `config` 传入 `RDFLibOntologyResolver(ontology_file="domain.owl")` 做**真正的 OWL/RDF 本体接地**，并在每个节点上打 `ontology_valid: bool` 标记（[data-models 文档](https://docs.cognee.ai/python-api/data-models)）。
- `DataPoint` 基类的 typed Pydantic 字段会在运行时被读成图的边类型。

**是否处理冲突**：⚠️ 有 `temporal` 模式（新旧事实作为带日期的 event 共存），有 `memify()` 做规则/上下文增强，但**未找到「显式冲突检测 + 裁决」机制的一手文档**。
**与 MemGraphRAG 差异**：
- **本体方向相反**：cognee 是 top-down（人写 OWL → 校验抽取结果，`ontology_valid` 标 flag）；MemGraphRAG 是 bottom-up（从事实归纳 schema → 按 `Freq(s) ≥ τ` 升级 → 反过来过滤事实）。cognee 需要领域专家提供本体，MemGraphRAG 不需要，这正是 MemGraphRAG 论文批评「predefined schema ... suffer from limited generalization and high manual costs」所指的做法。
- cognee 无 PPR，检索是 vector-seeded triplet search + LLM。
- cognee 是通用数据工程平台（含 dlt 结构化数据摄取、外键自动成边），覆盖面比 MemGraphRAG 宽得多但深度不同。

---

#### Supermemory

| 项 | 内容 |
|---|---|
| 机构 | Supermemory, Inc.（SF，创始人 Dhravya Shah） |
| 融资 | 公司博客称 $3M seed（Susa Ventures 领投，天使含 Jeff Dean、Logan Kilpatrick 等）。聚合站出现 $26M seed 数字，**无一手来源确认，应视为存疑** |
| 开源 | MIT（core engine + app），[supermemoryai/supermemory](https://github.com/supermemoryai/supermemory)，**29,046 stars**，last push 2026-08-24（高度活跃）；托管平台专有 |
| 论文 | ❌ 无 |

**核心机制**：自称五层 context —— User Profiles / Memory Graph / Retrieval / Extractors / Connectors。官方描述 *"Custom vector graph engine with **ontology-aware edges**. Knowledge updates, merges, contradicts, and infers"*（[公司博客](https://supermemory.ai/blog/supermemory-raises-3-million-and-building-the-best-memory-engine-for-llms)）。README 自称在 LongMemEval、LoCoMo、ConvoMem 三个基准上 #1 —— **自报成绩，未见第三方复现**。
**是否分层**：⚠️ 「五层」是产品功能分层（profile / graph / 检索 / 抽取 / 连接器），不是记忆抽象度分层。
**是否有 schema 层**：⚠️ 「ontology-aware edges」是营销表述，**未找到描述其本体机制的技术文档**。
**是否处理冲突**：⚠️ 宣称 "handles knowledge updates and contradictions"，机制细节未公开。
**与 MemGraphRAG 差异**：定位是「一个 API 拿到全套 context stack」的商业基础设施 + 消费级 App（Claude Code / Cursor / OpenCode 插件），与静态语料 QA 基本无交集。

---

#### Memobase

| 项 | 内容 |
|---|---|
| 机构 | memodb-io |
| 开源 | Apache-2.0，[memodb-io/memobase](https://github.com/memodb-io/memobase)，2,858 stars，**last push 2026-01-11（已停滞 7 个月以上，需注意）** |
| 论文 | ❌ 无 |

**核心机制**：**user profile 为中心**，不是 memory 集合。
- 用户数据存为 blobs → 进入 **buffer**（默认 `max_chat_blob_buffer_token_size: 1024`，或空闲 1h）→ `flush()` 批处理进长期 profile。刻意不在 hot path 做记忆化。
- profile 组织为 **topic / sub_topic 槽位**（如 `interests/movies`），可用 `config.yaml` 的 `additional_user_profiles` / `overwrite_user_profiles` 完全自定义（[local_config 文档](https://docs.memobase.io/references/local_config)）。
- 检索是「返回预编译好的 profile」，靠几次 SQL，官方称 <100ms。另有 event timeline 用于时间类问题。

**是否分层**：⚠️ buffer（短期）→ profile（长期）两级 + topic/sub_topic 两级嵌套，但不是抽象度层级。
**是否有 schema 层**：✅ **有，而且是「显式 type-level 模板」** —— profile 槽位定义就是一份 schema。但同样是 prescribed（人写 yaml），不是归纳出来的。
**是否处理冲突**：⚠️ 有**容量触发的重组**：槽位超 `max_pre_profile_token_size` 触发 re-summary，topic 的 subtopic 超 `max_profile_subtopics` 触发 re-organization。这是**压缩**而非**矛盾裁决**。
**与 MemGraphRAG 差异**：无图、无三元组、无 PPR。它解决的是「把用户画像结构化并低延迟供给 prompt」，与多跳语料 QA 无关。

---

#### Papr

| 项 | 内容 |
|---|---|
| 机构 | Papr AI（[platform.papr.ai](https://platform.papr.ai)） |
| 开源 | AGPL-3.0，[Papr-ai/memory-opensource](https://github.com/Papr-ai/memory-opensource)，**仅 74 stars**，last push 2026-04-16；核心能力在 Cloud |
| 论文 | ❌ 无 |

**核心机制**：「Predictive Memory Graph」。MongoDB（文档）+ Qdrant（向量）+ Neo4j（图）+ Redis（缓存）。打分是三成分加权：vector similarity 60% + transition probability 30% + normalized hotness 20%，再叠 graph traversal。提供 `tier0`（预测项）/ `tier1`（热记忆）的 Sync API 供端侧缓存。自称 Stanford **STaRK** benchmark #1（91%+）—— **注意 STaRK 是半结构化知识库检索基准，不是记忆基准**；该成绩为自报。
**是否分层**：⚠️ tier0/tier1 是**缓存热度分层**，不是记忆抽象分层。
**是否有 schema 层**：✅ 但**仅 Cloud** —— OSS/Cloud 对比表明确标注「GraphQL Instance with **Custom Ontology**」为 Cloud-only。
**是否处理冲突**：⚠️ 未找到冲突/失效机制的文档。
**与 MemGraphRAG 差异**：核心卖点是「预测下一步要什么 context 并预热缓存」，是延迟工程；MemGraphRAG 核心是构图质量。

---

#### Basic Memory

| 项 | 内容 |
|---|---|
| 机构 | Basic Machines |
| 开源 | **AGPL-3.0**，[basicmachines-co/basic-memory](https://github.com/basicmachines-co/basic-memory)，3,748 stars，last push 2026-08-24（活跃）；有托管版 |
| 论文 | ❌ 无 |

**核心机制**：**Markdown 文件为 single source of truth** + 本地 SQLite 索引。每个 .md 文件 = 一个 Entity；从文件里解析出 observations 与 wikilinks 构成知识图；通过 **MCP** 暴露 `write_note` / `build_context`（走 `memory://` URL，可指定 `depth`）/ `recent_activity` 等工具；文件与 DB 双向同步。
**是否分层**：❌
**是否有 schema 层**：⚠️ 有「typed relations and observations」，但是笔记内的轻量语义标记，非类型系统。
**是否处理冲突**：❌ 未找到。
**与 MemGraphRAG 差异**：本质是「个人 second brain over MCP」，面向的是人已经在写的笔记，不是语料库索引。

---

### 2.2 B 组：框架内建 memory（不是独立产品）

#### LangMem / LangGraph memory

| 项 | 内容 |
|---|---|
| 机构 | LangChain |
| 开源 | MIT，[langchain-ai/langmem](https://github.com/langchain-ai/langmem)，1,623 stars，last push 2026-08-11（仓库活跃）；[langchain-ai/langgraph](https://github.com/langchain-ai/langgraph) MIT，40,377 stars |
| 状态 | 未废弃。LangChain 1.0 废弃了 `ConversationBufferMemory` 等旧类，但 LangMem 保留为长期记忆层。**据[二手来源](https://rywalker.com/research/langmem)，PyPI 最新版仍是 2025-10 的 0.0.30（发布节奏缓慢），未从 PyPI 一手核实** |

**核心机制**：三类记忆（[官方概念文档](https://langchain-ai.github.io/langmem/concepts/conceptual_guide/)）：
| 类型 | 内容 | 存储形态 |
|---|---|---|
| Semantic | 事实与知识（用户偏好、knowledge triplets） | Profile 或 Collection |
| Episodic | 过往经历（few-shot 示例、会话摘要） | Collection |
| Procedural | **系统行为**（agent 改写自己的 system prompt / 规则） | Prompt rules 或 Collection |

存储建在 LangGraph `BaseStore` 上，用 **multi-level namespace** 组织（如 `("memories", "{org_id}", "{user_id}")`）；agent 通过 `create_manage_memory_tool` / `create_search_memory_tool` 自行增删改查。

**是否分层**：⚠️ 「三类记忆」是**类型划分**；真正的层级在 namespace（org → user → …），那是**多租户作用域**层级。另有 checkpointer（thread 内）vs Store（跨 thread）的两级。
**是否有 schema 层**：⚠️ 支持用户传 Pydantic schema 约束记忆结构，无本体层。
**是否处理冲突**：⚠️ memory manager 会 upsert/delete，靠 LLM 判断，无显式算法。
**独有能力**：**procedural memory（agent 改写自身 prompt）在本次调研的所有方案中是 LangMem 独有的**。这与 MemGraphRAG 完全正交。

#### LlamaIndex Memory

| 项 | 内容 |
|---|---|
| 开源 | MIT，[run-llama/llama_index](https://github.com/run-llama/llama_index)，51,852 stars，last push 2026-08-24 |

**核心机制**（[官方文档](https://developers.llamaindex.ai/python/framework/module_guides/deploying/agents/memory/)）：短期 = FIFO 消息队列；超 token 限制后 flush 到长期的 **Memory Blocks**：
- `StaticMemoryBlock`（静态信息，priority=0 恒保留）
- `FactExtractionMemoryBlock`（LLM 抽事实，`max_facts=50`，超限自动摘要压缩）
- `VectorMemoryBlock`（批量消息入向量库）

取用时短期+长期合并，超限按 `priority` 顺序 `truncate()`。
**是否分层**：✅ 两级（short-term / long-term），+ block 内的 priority 顺序。容量轴。
**是否有 schema 层**：❌
**是否处理冲突**：❌ `max_facts` 超限是**摘要压缩**，不是矛盾裁决。

---

### 2.3 C 组：学术记忆架构

| 方案 | 机构/作者 | 发表 | 代码 | 层数与层的内容 | schema 层 | 冲突处理 |
|---|---|---|---|---|---|---|
| **MemGPT** | Packer et al.（UC Berkeley） | [arXiv:2310.08560](https://arxiv.org/abs/2310.08560) | 见 Letta | **2 级**：main context（system instr / working context / FIFO queue）↔ external context（recall / archival） | ❌ | ❌ LLM 自行 function call 搬运 |
| **MemoryBank** | Zhong, Guo, Gao, Wang | AAAI 2024（[10.1609/aaai.v38i17.29946](https://doi.org/10.1609/aaai.v38i17.29946)）；[arXiv:2305.10250](https://arxiv.org/abs/2305.10250) | MIT，[zhongwanjun/MemoryBank-SiliconFriend](https://github.com/zhongwanjun/MemoryBank-SiliconFriend)，447 stars，**last push 2023-05-24（已停更 3 年）** | **3 级**：In-Depth Memory Storage（逐轮带时间戳原始对话）→ **Hierarchical Event Summary**（daily event summary，再合成 global event summary）→ User Portrait（人格评估）。论文原文称 "multi-layered memory landscape" | ❌ | ⚠️ 只有 **Ebbinghaus 遗忘曲线**的时间衰减/强化，不是矛盾裁决 |
| **A-MEM** | Xu et al.（Rutgers / AGI Research） | **NeurIPS 2025**（仓库描述确认）；[arXiv:2502.12110](https://arxiv.org/abs/2502.12110) | MIT，[agiresearch/A-mem](https://github.com/agiresearch/A-mem)（1,156★，2025-12-12）、[WujiangXu/A-mem](https://github.com/WujiangXu/A-mem)（945★，2026-03-05）、[WujiangXu/A-mem-sys](https://github.com/WujiangXu/A-mem-sys)（385★，2026-03-15，production-ready 版） | ❌ **扁平的 note 网络**。Zettelkasten：note construction（content / timestamp / keywords / tags / contextual description / embedding / links）→ link generation（top-k 相似 → LLM 判定是否真实概念关联）→ **memory evolution**（新记忆触发旧 note 的 context/keywords/tags 改写） | ❌ 论文明确 "without predetermined memory operations or **fixed schemas**" | ⚠️ memory evolution 是**改写/精炼**旧 note，不是冲突判定 |
| **MemoryOS** | Kang, Ji, Zhao, Bai（BAI-LAB） | **EMNLP 2025 main（Oral）**（[2025.emnlp-main.1318](https://aclanthology.org/2025.emnlp-main.1318/)）；[arXiv:2506.06326](https://arxiv.org/abs/2506.06326) | Apache-2.0，[BAI-LAB/MemoryOS](https://github.com/BAI-LAB/MemoryOS)，1,559 stars，last push 2026-07-07 | ✅ **3 级**：STM（即时对话）→ MTM（复现话题摘要，段页式组织）→ LPM（用户/agent 长期人格画像）。STM→MTM 走 dialogue-chain FIFO；MTM→LPM 走 **heat 分数**（访问频次 × 交互长度 × 时间衰减，超阈值触发） | ❌ | ⚠️ 只有 heat 驱动的晋升/淘汰 |
| **MIRIX** | Wang & Chen（Mirix AI） | [arXiv:2507.07957](https://arxiv.org/abs/2507.07957) | Apache-2.0，[Mirix-AI/MIRIX](https://github.com/Mirix-AI/MIRIX)，3,434 stars，last push 2026-08-20（活跃） | ⚠️ **不是层级，是 6 种并列类型**：Core / Episodic / Semantic / Procedural / Resource / Knowledge Vault，由 meta agent + 8 个专用 agent 协调。LOCOMO 85.4%（自报 SOTA），另有 ScreenshotVQA 多模态场景 | ❌ | ⚠️ 文档提到 "configurable retention and decay policies"；「auto-dream consolidation 合并重复/清理过期」仅见于搜索摘要，**未从官方文档一手核实** |
| **SECOM / SeCom** | Pan et al.（**Microsoft Research**） | **ICLR 2025**；[arXiv:2502.05589](https://arxiv.org/abs/2502.05589) | MIT，[microsoft/SeCom](https://github.com/microsoft/SeCom)，61 stars，last push 2025-03-01 | ❌ **单粒度**。论文的贡献恰恰是论证「记忆单元粒度」这一个维度：turn-level / session-level / 摘要都不够好，**segment-level（话题连贯分段）最优**；再用 LLMLingua-2 做 compression-based denoising | ❌ | ❌ 不涉及 |
| **HEMA** | 单作者（韩文期刊 KJAI 2025 vol.13 no.2，[DOI 10.24225/kjai.2025.13.2.1](https://www.kci.go.kr/kciportal/ci/sereArticleSearch/ciSereArtiView.kci?sereArticleSearchBean.artiId=ART003219343)）；[arXiv:2504.16754](https://arxiv.org/abs/2504.16754) | **未找到官方开源仓库** | ⚠️ **2 个并列组件**：Compact Memory（滚动单句摘要 `S_t = Summarizer(S_{t-1}, u_t)`，每 100 轮做 summary-of-summaries → 构成 2 级摘要层级）+ Vector Memory（chunk embeddings，FAISS IVF-4096/OPQ-16，**semantic forgetting = 按年龄加权剪枝低显著度 chunk**） | ❌ | ❌ 只有遗忘剪枝 |
| **MemOS**（附，易与 MemoryOS 混淆） | MemTensor (Shanghai) + SJTU 等 | [arXiv:2507.03724](https://arxiv.org/abs/2507.03724) | Apache-2.0，[MemTensor/MemOS](https://github.com/MemTensor/MemOS)，**10,954 stars**，last push 2026-08-24（活跃） | ✅ **3 级但轴向完全不同**：plaintext（外部文档，"硬盘"）/ activation（KV-cache，"内存"）/ parametric（LoRA 权重，"CPU cache"）。统一容器 `MemCube`（payload + provenance/versioning/ACL 元数据）+ MemScheduler / MemLifecycle / MemGovernance；支持 caching（plaintext→activation）与 hardening（→parametric） | ❌ | ⚠️ MemLifecycle/MemOperator 做 merge 与重构，非矛盾裁决 |

---

### 2.4 D 组：主流大模型厂商的记忆能力

**判定标准**：是否提供「托管的抽取 + 整合 + 检索」记忆服务，而不只是「会话状态持久化」。

| 厂商 | 产品 | 是否托管记忆服务 | 机制 |
|---|---|---|---|
| **OpenAI** | ChatGPT memory（消费端）；API 侧：**Conversations API** + `previous_response_id` + server-side **compaction** | ❌ **不是**。API 侧提供的是**会话状态持久化 + 上下文压缩**，不是记忆抽取/整合服务 | `store=true` 的 response 默认保存 30 天（有 TTL）；Conversations API 的 items **无 30 天 TTL**；`context_management.compact_threshold` 触发服务端压缩，产出不透明的加密 compaction item；`/responses/compact` 可主动压缩。注意：即使用 `previous_response_id`，历史 input token **仍计费**。[官方文档](https://developers.openai.com/api/docs/guides/conversation-state)、[compaction](https://developers.openai.com/api/docs/guides/compaction) |
| **Anthropic** | **memory tool** `memory_20250818` + **context editing** | ❌ **不是托管**。存储完全由开发者自己持有 | 客户端工具：Claude 只是**请求**在 `/memories` 下做 view/create/str_replace/insert/delete/rename，实际文件操作由你的应用执行、映射到你自己的存储。需 beta header `context-management-2025-06-27`。配合 context editing（`clear_tool_uses_20250919`）时须把 `memory` 放进 `exclude_tools`。**文档强制要求做路径穿越防护**。可用于 Claude API / Amazon Bedrock / Google Vertex AI。[官方文档](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)、[发布博客](https://claude.com/blog/context-management) |
| **Google** | **Vertex AI Agent Engine Memory Bank**（public preview） | ✅ **是** | 用 Gemini **异步**从 Agent Engine Sessions 的会话历史抽取事实/偏好，按 scope（如 user ID）持久化；`generate_memories()` 时用 Gemini **consolidate 并 resolve contradictions**（官方举例：从「我总吃水果冰淇淋」到「我吃了香草冰淇淋」会被合并更新）；召回支持全量或 embedding 相似检索。已集成 ADK / Agent Engine Sessions，也支持 LangGraph、CrewAI。另有独立的 context caching（成本优化，与记忆无关）。[官方公告](https://cloud.google.com/blog/products/ai-machine-learning/vertex-ai-memory-bank-in-public-preview) |
| **AWS** | **Bedrock AgentCore Memory**（AWS Summit NYC 2025 发布） | ✅ **是，且策略化程度最高** | 两类记忆：short-term（单会话逐轮原始事件）+ long-term（跨会话抽取的洞见）。内建策略四种：**Semantic / User Preference / Summary / Episodic**。每种策略由 **Extraction → Consolidation →（Episodic 还有）Reflection** 步骤组成，每步是「instructions + output schema」的 system prompt。可用「built-in with overrides」自定义 prompt 与模型（**但 output schema 不可改**），或用 self-managed strategy 完全自建。官方明确提到自定义 prompt 可控制「how to **resolve conflicts between contradictory information**」。[开发者文档](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory.html)、[built-in strategies](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/built-in-strategies.html) |

**结论**：**Google 与 AWS 已提供真正的托管记忆服务；OpenAI 与 Anthropic 没有** —— OpenAI 卖的是会话状态与压缩，Anthropic 卖的是一个「让模型请求文件操作」的协议，存储与策略都归开发者。

---

### 2.5 E 组：名字/位置相近但不是记忆层

| 项目 | 实际定位 | 为何常被混入 |
|---|---|---|
| **txtai** | Apache-2.0，[neuml/txtai](https://github.com/neuml/txtai)，12,904 stars，last push 2026-08-25（高度活跃）。NeuML 出品，自称 *"all-in-one AI framework for semantic search, LLM orchestration and language model workflows"* | 它的 embeddings database 是「向量索引 + graph networks + 关系库」的并集，还有 semantic graph 做主题建模、agents（基于 smolagents）。但**官方从不把自己定位为 memory layer**，没有 per-user 记忆、没有抽取/整合/失效流程。它和 MemGraphRAG 更像同类（检索基础设施），和 Mem0 不是同类 |
| **HippoRAG / HippoRAG 2** | MIT，[OSU-NLP-Group/HippoRAG](https://github.com/OSU-NLP-Group/HippoRAG)，3,961 stars，last push 2026-08-23。NeurIPS'24 + ICML'25（[arXiv:2405.14831](https://arxiv.org/abs/2405.14831)、[arXiv:2502.14802](https://arxiv.org/abs/2502.14802)） | **名字里有 long-term memory，实际是静态语料 GraphRAG。这是 MemGraphRAG 真正的直系前身**（README 明示 builds upon）。它把语料 OpenIE 成**schema-less** KG（论文原文："our **schema-less** KG or hippocampal index"），用 PPR 从 query 实体（seed nodes）传播到 passage 排序。HippoRAG 2 加入 passage 节点参与 PPR。**MemGraphRAG 的 schema 层，正是对 HippoRAG「schema-less」的直接补充** |
| **Microsoft GraphRAG / LightRAG / RAPTOR / GFM-RAG** | 静态语料 GraphRAG | 都是 MemGraphRAG 论文的 baseline，不是记忆产品 |

---

## 3. 重点问题 1：谁真正有「分层记忆」？

按**分层轴**分类，这比按「有几层」更能说明问题。

### 轴 A：抽象度（raw text → 结构化事实 → 高层抽象）—— 与 MemGraphRAG 同轴

| 方案 | 层 | 证据 |
|---|---|---|
| **MemGraphRAG** | 3：`M_pas` 原文 → `M_fac` 事实三元组 → `M_ont` type-level schema | 论文 §4.1 |
| **Zep / Graphiti** | 3：episode subgraph（原始，non-lossy）→ semantic entity subgraph（实体+fact 边）→ community subgraph（实体簇+摘要） | 论文 §3.1 原文 "three hierarchical tiers of subgraphs"；"hierarchical organization—from episodes to facts to entities to communities" |
| **MemoryBank** | 3：逐轮原始对话 → hierarchical event summary（daily → global）→ user portrait | 论文 §2.1 "multi-layered memory landscape"、"Hierarchical Event Summary" |

**这一轴上只有 3 家，而 Zep/Graphiti 是唯一同时具备「三层 + 层间双向索引」的方案。**

### 轴 B：容量 / 时效（in-context vs 外存、近期 vs 远期）

| 方案 | 层 | 证据 |
|---|---|---|
| **MemGPT / Letta** | 2：main context（system instr / working context / FIFO queue）↔ external context（recall / archival） | MemGPT 论文 §2 |
| **MemoryOS** | 3：STM → MTM（heat 分数晋升）→ LPM | EMNLP 2025 论文 §3.1 |
| **LlamaIndex** | 2：short-term FIFO → long-term Memory Blocks（priority 截断序） | 官方文档 |
| **HEMA** | 2 个组件 + Compact Memory 内部 2 级摘要（summary-of-summaries / 每 100 轮） | arXiv:2504.16754 |
| **Memobase** | 2：buffer → profile（+ topic/sub_topic 两级嵌套） | 官方文档 |
| **AWS AgentCore** | 2：short-term 原始事件 → long-term 抽取洞见 | AWS 文档 |
| **Papr** | tier0 / tier1（缓存热度，非记忆抽象） | platform.papr.ai |

### 轴 C：表示形式

| 方案 | 层 |
|---|---|
| **MemOS** | 3：plaintext / activation(KV-cache) / parametric(LoRA) |

### 非层级：类型划分（容易被误报成「分层」）

| 方案 | 实际是 |
|---|---|
| **MIRIX** | 6 种**并列**类型：Core / Episodic / Semantic / Procedural / Resource / Knowledge Vault |
| **LangMem** | 3 种**并列**类型：Semantic / Episodic / Procedural（真正的层级在 namespace 作用域） |
| **AWS AgentCore 策略** | 4 种**并列**策略：Semantic / User Preference / Summary / Episodic |

### 明确无分层

**Mem0**（单层记忆集合 / 单层图）、**Mem0^g**、**A-MEM**（扁平 note 网络，论文明确反对固定结构）、**SECOM**（单粒度 segment，论文主题就是论证粒度选择）、**Basic Memory**、**cognee**（多视图并列，无论文级层定义）、**Supermemory**（「五层」是产品功能分层）。

---

## 4. 重点问题 2：谁有「本体 / schema / 类型层」？

严格区分三档：

**① 真正的 type-level schema（可作为独立层被检索/用于过滤/参与裁决）**

只有 **MemGraphRAG**。`M_ont` 存 `(t_h, r, t_t)` 与抽取频次，`Freq(s) ≥ τ` 才升级为 stable schema，只有对齐 stable schema 的 fact 才被激活进图，检索时 `M_ont` 也是召回来源之一，冲突裁决时 schema 约束是 `A_res` 的输入。消融实验显示去掉 Schema Filter 在 2Wiki / G-Medical 上明显掉点。

**② 有 schema/本体机制，但由用户预先给定（prescribed）**

| 方案 | 形式 | 一手来源 |
|---|---|---|
| **cognee** | `RDFLibOntologyResolver(ontology_file=...)` 做真正的 OWL/RDF 接地，节点带 `ontology_valid` flag；`graph_model` 传自定义 Pydantic 模型约束抽取 schema；`DataPoint` 的 typed 字段在运行时变成边类型 | [cognify 文档](https://docs.cognee.ai/python-api/cognify)、[data-models 文档](https://docs.cognee.ai/python-api/data-models) |
| **Graphiti** | Pydantic 模型声明自定义 entity types 与 edge types；`getzep/zep` 有 `ontology/`（default ontology definitions） | [Graphiti README](https://github.com/getzep/graphiti) |
| **Memobase** | `config.yaml` 里的 profile `topic` / `sub_topics` 槽位定义（`additional_user_profiles` / `overwrite_user_profiles`） | [local_config 文档](https://docs.memobase.io/references/local_config) |
| **Papr（Cloud only）** | 「GraphQL Instance with Custom Ontology」在 OSS/Cloud 对比表中标为 Cloud-only | [memory-opensource README](https://github.com/Papr-ai/memory-opensource) |
| **AWS AgentCore** | 每个内建策略有固定 output schema（built-in-with-overrides 可改 prompt **但不可改 output schema**；要改 schema 必须用 self-managed strategy） | [memory-custom-strategy 文档](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/memory-custom-strategy.html) |
| **LangMem / LlamaIndex** | 用户可传 Pydantic schema 约束记忆结构 | 官方文档 |

**③ 只有 entity typing，没有 type-level 关系模式**

**Mem0^g**：entity extractor 抽「实体及其类型」，但类型只是节点属性，不构成可检索的模式层。**这是最容易被误判为「有 schema 层」的一项。**

**④ 宣称有但技术细节不可核实**

- **Graphiti 的 "learned ontology"**：README 宣传 *"or let structure emerge from your data (learned)"*，但**论文中未找到对应算法描述，也未找到实现文档**。这是唯一在宣传上接近「本体归纳」的方案，但无法核实。
- **Supermemory 的 "ontology-aware edges"**：仅见于公司博客营销文案，**未找到技术文档**。

**结论**：**「从事实三元组按频次归纳本体 → 用本体反向过滤事实」这条闭环，在本次调研的全部方案中未找到对应实现。** 这与 MemGraphRAG 论文自己的定位一致 —— 它批评 predefined schema「limited generalization and high manual costs」（正是 cognee 那一路），也批评 bottom-up community summarization「susceptible to error propagation」（正是 Graphiti/MS-GraphRAG 那一路），走的是第三条路。同时也要看到，**MemGraphRAG 的对手 HippoRAG 明确自称 schema-less，所以「加 schema 层」在 GraphRAG 谱系内部是新的，但「有 schema」在 agent memory 谱系里并不新鲜**（cognee 早就有 OWL）—— 真正新的是**归纳方向**。

---

## 5. 重点问题 3：谁处理知识冲突 / 时效性？

### 5.1 三种范式

**范式 1：LLM 决策 CRUD（最主流）**

- **Mem0**：召回 top-10 相似记忆 + 候选事实交给 LLM，通过 tool call 返回 `ADD` / `UPDATE` / `DELETE` / `NOOP`。Algorithm 1 明确 `DELETE` 的条件是 "Information conflicts with existing memory"。
- **Mem0^g**：进一步有「conflict detection mechanism」+「LLM-based update resolver」，判定旧关系 obsolete 后**标记 invalid 而非物理删除**，"to enable temporal reasoning"。
- **Vertex AI Memory Bank**：`generate_memories()` 用 Gemini consolidate 并 "resolving contradictions"。
- **AWS AgentCore**：Consolidation step「决定是写新记录还是更新已有记录」；自定义 prompt 可指定 "how to resolve conflicts between contradictory information"。
- **LangMem / LlamaIndex**：LLM upsert/delete，无显式冲突概念。

**范式 2：双时间轴 + 失效不删除（时效性最强）**

- **Graphiti**：4 个时间戳 `t_valid` / `t_invalid`（世界时间）+ `t'_created` / `t'_expired`（事务时间）。LLM 比对新边与语义相近的旧边，发现**时间重叠的矛盾**时，把旧边的 `invalid_at` 设为新事实的 `valid_at`、`expired_at` 设为当前系统时间，再建新边。因此支持 point-in-time 查询（"2025-12-01 时我们认为什么是真的？"）与完整审计。
- **cognee**：`temporal` 模式下新旧事实作为带日期的 event 并存。

**范式 3：衰减 / 遗忘（不是冲突处理，容易被误报）**

- **MemoryBank**：Ebbinghaus 遗忘曲线，按时间与显著度强化或遗忘。
- **HEMA**：semantic forgetting，按年龄加权剪枝低显著度 chunk。
- **MemoryOS**：heat 分数（频次 × 长度 × 时间衰减）驱动晋升/淘汰。
- **Memobase**：容量超限触发 re-summary / re-organization。
- **MIRIX**：文档提「configurable retention and decay policies」。

### 5.2 与「LLM 冲突检测 + 基于原文证据消解」的差异

| 维度 | 主流做法（Mem0 / Graphiti / Memory Bank / AgentCore） | MemGraphRAG |
|---|---|---|
| **裁决证据** | **新旧记忆本身 + 时间戳**。Graphiti 的 episode 保留了 provenance 但**冲突判定时不回溯 episode 取证** | `A_res` 显式使用 `M_pas` 的**原文 passage 作为历史证据**，外加 `M_ont` 的 schema 结构约束 |
| **冲突分类** | 单一类型：Mem0 = 语义矛盾；Graphiti = 时间重叠矛盾 | **三类**：Mutually Exclusive（逻辑不兼容）/ Temporal（时间锚缺失导致的时变状态冲突）/ **Granularity（同一实体/概念抽象层级不一致）** |
| **Granularity 冲突** | ❌ 全部方案均无此概念 | ✅ 独有 |
| **分工** | 单个 LLM 调用同时判定 + 执行 | **检测与消解解耦**：`A_det` 异步扫描出 conflict set，`A_res` 按连通冲突组裁决 |
| **处理单位** | 逐条记忆 / 逐条边 | **连通的 conflict group** |
| **时效性建模** | Graphiti 最强（双时间轴 + point-in-time 查询）；Mem0^g 中等（invalid 标记） | ⚠️ **较弱**。MemGraphRAG 把 temporal conflict 当作构图期一次性清理的噪声，**没有 valid/invalid 区间，无法做 point-in-time 查询** —— 这是静态语料假设的直接后果 |
| **触发时机** | 在线增量写入时 | 离线构图时 |

**一句话**：MemGraphRAG 在**证据溯源深度**（回到原文）和**冲突类型覆盖**（三类）上比所有 agent memory 方案更细；但在**时效性表达能力**上明显弱于 Graphiti —— 因为它面对的是静态语料，本来就不需要回答「去年这个事实是否成立」。**这不是缺陷，是场景决定的取舍。**

---

## 6. 重点问题 4：本质场景差异，谁是真竞品

### 6.1 三条正交的差异

**① 数据是「语料」还是「事件流」**

MemGraphRAG 输入是一个 UTF-8 纯文本语料（README 的 `--corpus datasets/corpus/corpus.txt`），一次性 chunk（256 tokens / overlap 32）+ OpenIE + 构图，产出 `memory.json`、`memory_graph.graphml`、embedding stores。agent memory 输入是**永不结束的、按用户分片的事件流**，每条消息都可能触发写入，且必须低延迟（Memobase <100ms、Zep sub-200ms p95、Papr <150ms）。

**② 「memory」这个词指的是完全不同的东西**

| | MemGraphRAG 的 memory | agent memory 的 memory |
|---|---|---|
| 生命周期 | **构图期的临时全局状态**，索引完成后固化为图 | **产品的持久资产**，跨会话跨月存在 |
| 作用 | 让抽取 agent 有全局视野，抗主题漂移/冲突/碎片 | 让 agent 记住用户 |
| 主体 | 语料 | 用户 / agent |
| 隔离 | 一个语料一张大图 | **每用户一张小图，百万张**（Zep 的 Context Graph Engine 明确为此设计） |

MemGraphRAG 论文对「memory」的定义是显式的：*"a memory-based multi-agent system to ensure high-quality **graph construction**"*、*"a persistent global state ... to prevent irrelevance and fragmentation"*。它是**构图工具**，不是记忆服务。

**③ 评测集零重叠 —— 最硬的证据**

| 阵营 | 评测集 |
|---|---|
| MemGraphRAG（及其 baseline HippoRAG / LightRAG / MS-GraphRAG / GFM-RAG） | HotpotQA、2WikiMultiHopQA、MuSiQue、GraphRAG-Bench(Medical/Novel) |
| Mem0 / Zep / MemoryOS / MIRIX / A-MEM / SECOM / MemOS / Supermemory | LOCOMO、LongMemEval、ConvoMem、Long-MT-Bench+、ScreenshotVQA、MemoryAgentBench |

**没有一个交集。** 而且 MemGraphRAG 论文**从未把任何 agent memory 系统列为 baseline**，Mem0/Zep 论文也**从未把 HippoRAG 列为主要对手**（MemoryAgentBench 的综述里 HippoRAG 才与 Mem0 并列，但那是评测框架在做跨谱系归类）。

### 6.2 谁是真竞品，谁只是名字像

**真正的技术竞品（同轴分层 + 图结构，架构层面可比）**

1. **Zep / Graphiti** —— **唯一的真正对手**。三层抽象度层级 + 层间双向索引 + 图检索，与 MemGraphRAG 结构同构。真正的差异只在三处：最高层是 community 摘要还是 type-level schema；冲突裁决是否回溯原文；增量在线 vs 离线批量。如果 MemGraphRAG 要论证「schema 层优于 community 层」，Graphiti 是最该被拿来对比的系统 —— 而论文没有做这个对比。
2. **cognee** —— 唯一有真本体（OWL/RDF）的开源记忆方案，且是 top-down 与 MemGraphRAG bottom-up 的**方法论对照**。它同样做「文档 → 图 → 图检索」，场景重叠度实际上高于 Mem0。
3. **Mem0^g** —— 有 entity typing + 显式 conflict detection/resolution + 图检索，机制清单与 MemGraphRAG 重合度高，但目标场景（对话）不同。
4. **HippoRAG / HippoRAG 2**（虽然名字里带 memory）—— 严格来说这是**直系前身而非竞品**（MemGraphRAG 直接建在它上面、共用 PPR 与 1000 题设定），但在「静态语料多跳 QA + PPR」这个赛道里它是 MemGraphRAG 需要击败的对象，也确实是论文里最强的 baseline（MuSiQue 38.30%、G-Novel 56.48%）。

**只是名字像 / 完全不同赛道**

- **Letta / MemGPT**：agent 运行时与上下文分页，无图、无三元组、无本体、无语料索引。
- **A-MEM**：扁平 note 网络，论文明确反对固定 schema。理念上与 MemGraphRAG 相反。
- **MemoryOS / MemoryBank / HEMA / MemOS**：分层轴分别是时效、时效、时效、表示形式。除 MemoryBank 有三层抽象度外，都与 MemGraphRAG 不同轴。
- **SECOM**：单粒度分段，论文主题就是「不要多层，选对一个粒度」。
- **MIRIX**：并列六类型 + 屏幕监控多模态场景。
- **LangMem / LlamaIndex**：框架内建组件，不是独立方案。
- **Memobase / Supermemory / Papr / Basic Memory**：用户画像 / 商业 context API / 预测缓存 / 个人笔记，全部面向人和会话。
- **txtai**：检索框架，官方从不自称 memory layer。
- **OpenAI / Anthropic**：会话状态与上下文压缩、客户端文件工具，不是记忆服务。
- **Google Memory Bank / AWS AgentCore Memory**：真托管记忆服务，但面向 per-user 会话抽取，与静态语料 QA 无交集。

### 6.3 给 MemGraphRAG 定位的建议

MemGraphRAG **不应该**把自己放进「记忆层」市场对标 Mem0/Zep —— 那个市场的评价标准是 LOCOMO/LongMemEval 分数、写入延迟、per-user 隔离、时效性查询，MemGraphRAG 一项都不占优（也不需要占优）。它真正的定位是论文里已经写好的那句：**"a universal high-quality graph constructor"** —— 消融实验显示替换 HippoRAG / MS-GraphRAG 的图后各自都涨点，这是比「又一个 memory 系统」更清晰、更可辩护的卖点。

如果确实要进入 agent memory 领域，最小可行的改造是三件事：（a）给 `M_fac` 的三元组加上 valid/invalid 区间，把 temporal conflict 从「构图期清噪」变成「可查询的时间维度」；（b）把离线批量构图改成增量写入；（c）加 per-user 图隔离。这三件事分别对应 Graphiti 已有的 bi-temporal 模型、增量 label propagation 和 Context Graph Engine —— 工程量都不小，且第一件会改动 `M_fac` 的数据模型与 `A_res` 的裁决逻辑。

---

## 7. 记忆相关 benchmark

| Benchmark | 出处 | 规模与内容 | 代码/数据 |
|---|---|---|---|
| **LOCOMO** | Maharana, Lee, Tulyakov, Bansal, Barbieri, Fang（Snap Research），**ACL 2024**（2024.acl-long.747） | 10 段超长对话。**注意论文与项目页数字不一致**：论文摘要写「~600 turns / 16K tokens / 最多 32 sessions」，[项目页](https://snap-research.github.io/locomo/)写「300 turns / 9K tokens / 最多 35 sessions」。任务：QA、event graph summarization、multi-modal dialogue generation | [snap-research/locomo](https://github.com/snap-research/locomo)，License: Other，1,122 stars，**last push 2024-08-13（已停更）** |
| **LongMemEval** | Wu et al.，**ICLR 2025**，[arXiv:2410.10813](https://arxiv.org/abs/2410.10813) | 500 题，**五种核心能力**：Information Extraction / Multi-Session Reasoning / **Knowledge Updates** / **Temporal Reasoning** / Abstention。可自由扩展 haystack 长度。论文还给出 indexing→retrieval→reading 三段框架与三种优化（session decomposition、fact-augmented key expansion、time-aware query expansion） | [xiaowu0162/LongMemEval](https://github.com/xiaowu0162/LongMemEval)，MIT，1,030 stars，last push 2026-05-11。**ClickHouse 的 fork README 提到 2026-05 有 LongMemEval-V2（agentic context），未在上游一手核实** |
| **ConvoMem** | Salesforce AI Research，[arXiv:2511.10523](https://arxiv.org/abs/2511.10523)（2025-11-13） | **75,336 QA 对**，6 类 evidence（user facts / assistant recall / preferences / temporal changes / implicit connections 等），100 personas，40,000 filler 对话，15 档 context size（1→300）。指标含 exact match / semantic match / **abstention accuracy** / multi-evidence recall。论文结论标题即「Why Your First 150 Conversations Don't Need RAG」 | [SalesforceAIResearch/ConvoMem](https://github.com/SalesforceAIResearch/ConvoMem)，Apache-2.0，25 stars；[HF dataset](https://huggingface.co/datasets/Salesforce/ConvoMem) |
| **MemoryAgentBench** | Hu et al.，[arXiv:2507.05257](https://arxiv.org/pdf/2507.05257) | **四种能力**：accurate retrieval / test-time learning / long-range understanding / **conflict resolution（含 selective forgetting）**。自建两个数据集 EventQA 与 **FactConsolidation**。评测了 MIRIX、MemGPT 等商业 memory agent + long-context agent + RAG agent。结论：**没有系统在四个维度上全面领先** | 论文中给出 |
| **ImplexConv** | Chen et al.（据 ConvoMem 论文引用） | 2,500 例，专测 implicit reasoning（opposed / supportive 推理，相关信息藏在语义远距连接中），配 hierarchical TaciTree 框架 | 未独立核实 |
| **Long-MT-Bench+** | SeCom 论文使用 | 长对话基准，与 LOCOMO 并用 | 见 [microsoft/SeCom](https://github.com/microsoft/SeCom) |
| **DialSeg711 / TIAGE / SuperDialSeg** | SeCom 论文使用 | 对话分段基准（评测分段模型本身，非记忆） | 同上 |
| **ScreenshotVQA** | MIRIX 论文自建 | 每序列近 20,000 张高分辨率屏幕截图的多模态记忆基准 | [arXiv:2507.07957](https://arxiv.org/abs/2507.07957) |
| **STaRK** | Stanford | Papr 自称 #1（91%+）。**注意这是半结构化知识库检索基准，不是记忆基准** | platform.papr.ai 自报 |
| **GraphRAG-Bench** | GraphRAG-Bench 团队，**ICLR 2026**（据 MemGraphRAG README） | MemGraphRAG 用的 G-Medical / G-Novel 来自这里。**GraphRAG 侧基准，非记忆基准** | [GraphRAG-Bench/GraphRAG-Benchmark](https://github.com/GraphRAG-Bench/GraphRAG-Benchmark) |

**关于 LOCOMO 的可靠性**：有第三方博客称 LOCOMO 的 answer key 存在不低的错误率，且 LLM-as-a-judge 实现差异会导致分数不可比。**这些批评只见于二手来源，未找到论文级或官方来源，不作为结论采用** —— 但由于几乎所有 memory 方案都在 LOCOMO 上自报 SOTA（Mem0 66.88%、MIRIX 85.4%、MemoryOS +49.11% F1、Supermemory 自称 #1），**跨论文的 LOCOMO 数字本身不可直接横向比较**（judge 模型、题目子集、prompt 均不同），这一点是确定的。

---

## 8. 汇总对照表

| 方案 | 机构 | 开源/协议 | 活跃度（2026-08-25） | 分层？ | 分层轴 | schema 层？ | 冲突处理 | 与 MemGraphRAG 关系 |
|---|---|---|---|---|---|---|---|---|
| **MemGraphRAG** | 厦门大学 | MIT / 203★ | push 2026-06-20 | ✅ 3 | 抽象度 | ✅ **归纳式** | ✅ 三类 + 原文取证 | — |
| **Zep / Graphiti** | Zep AI | Apache-2.0 / 30.3k★ | push 2026-08-21 | ✅ 3 | 抽象度 | ⚠️ prescribed Pydantic | ✅ 双时间轴失效 | **最强竞品，结构同构** |
| **cognee** | topoteretes | Apache-2.0 / 30.2k★ | push 2026-08-24 | ⚠️ 多视图 | — | ✅ **OWL/RDF**（prescribed） | ⚠️ temporal 并存 | **本体方法论对照** |
| **Mem0 / Mem0^g** | Mem0（$24M） | Apache-2.0 / 64.0k★ | push 2026-08-24 | ❌ | — | ⚠️ 仅 entity typing | ✅ CRUD + invalidate | 机制近，场景远 |
| **HippoRAG / 2** | OSU NLP | MIT / 4.0k★ | push 2026-08-23 | ⚠️ 2（phrase+passage） | 抽象度 | ❌ **明确 schema-less** | ❌ | **直系前身 + 最强 baseline** |
| **Letta / MemGPT** | Letta | Apache-2.0 / 24.4k★ | push 2026-08-23 | ✅ 2 | 容量 | ❌ | ⚠️ agent 自行改写 | 正交 |
| **Supermemory** | Supermemory Inc. | MIT / 29.0k★ | push 2026-08-24 | ⚠️ 产品分层 | — | ⚠️ 宣称，无文档 | ⚠️ 宣称 | 名字像 |
| **MemOS** | MemTensor + SJTU | Apache-2.0 / 11.0k★ | push 2026-08-24 | ✅ 3 | **表示形式** | ❌ | ⚠️ merge | 不同轴 |
| **MIRIX** | Mirix AI | Apache-2.0 / 3.4k★ | push 2026-08-20 | ❌ 6 类并列 | — | ❌ | ⚠️ decay policies | 名字像 |
| **Basic Memory** | Basic Machines | **AGPL-3.0** / 3.7k★ | push 2026-08-24 | ❌ | — | ⚠️ typed relations | ❌ | 名字像 |
| **Memobase** | memodb-io | Apache-2.0 / 2.9k★ | **push 2026-01-11（停滞）** | ⚠️ 2 | 容量 | ✅ profile 槽位（prescribed） | ⚠️ 容量重组 | 名字像 |
| **LangMem** | LangChain | MIT / 1.6k★ | push 2026-08-11 | ⚠️ namespace | 作用域 | ⚠️ 用户 Pydantic | ⚠️ LLM upsert | 框架组件 |
| **MemoryOS** | BAI-LAB | Apache-2.0 / 1.6k★ | push 2026-07-07 | ✅ 3 | 时效 | ❌ | ⚠️ heat 晋升 | 不同轴 |
| **A-MEM** | Rutgers / AGI Research | MIT / 1.2k★ | push 2025-12-12 | ❌ 扁平 | — | ❌ 明确反 schema | ⚠️ note 改写 | 理念相反 |
| **MemoryBank** | Zhong et al. | MIT / 447★ | **push 2023-05-24（停更）** | ✅ 3 | 抽象度 | ❌ | ⚠️ Ebbinghaus 衰减 | 同轴但无 schema |
| **SeCom** | Microsoft Research | MIT / 61★ | push 2025-03-01 | ❌ 单粒度 | — | ❌ | ❌ | 主题相反 |
| **Papr** | Papr AI | **AGPL-3.0** / 74★ | push 2026-04-16 | ⚠️ 缓存 tier | 热度 | ✅ Cloud only | ⚠️ 未找到 | 名字像 |
| **HEMA** | 单作者（KJAI 2025） | **未找到仓库** | — | ⚠️ 2 组件 | 时效 | ❌ | ⚠️ 遗忘剪枝 | 不同轴 |
| **LlamaIndex Memory** | LlamaIndex | MIT / 51.9k★ | push 2026-08-24 | ✅ 2 | 容量 | ❌ | ❌ | 框架组件 |
| **txtai** | NeuML | Apache-2.0 / 12.9k★ | push 2026-08-25 | ❌ | — | ❌ | ❌ | **不是记忆层** |
| **Google Memory Bank** | Google Cloud | 闭源托管（preview） | — | ⚠️ session/memory | — | ❌ | ✅ Gemini consolidate | 托管记忆，场景远 |
| **AWS AgentCore Memory** | AWS | 闭源托管 | — | ✅ 2 | 容量 | ✅ 策略 output schema | ✅ Consolidation | 托管记忆，场景远 |
| **Anthropic memory tool** | Anthropic | 闭源 beta（客户端存储） | — | ❌ | — | ❌ | ❌ | **非托管** |
| **OpenAI Conversations/compaction** | OpenAI | 闭源 | — | ❌ | — | ❌ | ❌ | **非记忆服务** |

---

## 9. 明确「未找到可靠来源」的条目

1. **HEMA 的官方开源仓库** —— 未找到。
2. **cognee 的融资金额** —— 仅见某聚合站 $9.09M，无一手来源。
3. **Letta 的具体融资金额** —— 仅有 TechCrunch 提及「Felicis-backed」，未找到金额一手来源。
4. **Supermemory 的 $26M seed** —— 公司博客只说 $3M；$26M 只见于聚合站，且有独立分析明确指出该数字可能是数据错误。应视为存疑。
5. **Graphiti 的 "learned ontology" 实现** —— README 宣传语，论文与文档中未找到算法描述。
6. **Supermemory 的 "ontology-aware edges" 实现** —— 仅营销文案。
7. **MIRIX 的 "auto-dream consolidation"** —— 仅见于搜索引擎摘要，未在 docs.mirix.io 一手核实；官方文档可确认的只有 "configurable retention and decay policies"。
8. **LangMem 的 PyPI 最新版本与发布节奏** —— 仅二手博客（称 0.0.30 / 2025-10），未从 PyPI 一手核实。
9. **LongMemEval-V2** —— 仅见于 ClickHouse fork 的 README，未在上游 xiaowu0162/LongMemEval 一手核实。
10. **LOCOMO answer key 错误率与 LLM-judge 不一致性的量化批评** —— 仅二手博客。
11. **mem0ai/mem0-mcp 的归档状态** —— 二手来源称 2026-03 归档，未从 GitHub API 一手核实。
12. **cognee 的显式冲突检测/裁决机制** —— 有 temporal 模式与 memify()，但未找到「冲突检测 + 消解」的文档。
13. **Papr 的冲突/失效机制** —— 未找到。
14. **MemoryOS 作者所属机构** —— 仓库为 BAI-LAB，未核实具体高校归属。
