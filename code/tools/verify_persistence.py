#!/usr/bin/env python3
"""Exercise the MemGraphRAG persistence path without an LLM, GPU, or torch.

Runs the real ``filter_memory_ontology`` / ``build_memory_graph`` /
``install_memory_graph`` / ``save_memory_graph`` code on a tiny synthetic memory so
the storage behaviour can be observed directly instead of inferred from reading:

  1. facts whose schema is pruned (or was never assigned) disappear from memory,
  2. what ``frequency`` means on a schema node after each stage,
  3. the node and edge composition of the memory-derived graph,
  4. every file the pipeline writes, and whether the two GraphML dumps differ,
  5. whether the type (schema) layer receives any PPR seed mass,
  6. the on-disk form of the chunk / entity / fact vector stores,
  7. what a non-ASCII (e.g. Chinese) corpus looks like by the time it reaches memory.

Only pandas, pyarrow, python-igraph, numpy and tqdm need to be installed; the
heavy inference dependencies are replaced with import stubs.

    python code/tools/verify_persistence.py [--save-dir DIR]
"""
import argparse
import hashlib
import importlib
import importlib.abc
import importlib.machinery
import os
import shutil
import sys
import tempfile
import types

import numpy as np

CODE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, CODE_ROOT)

# Load the genuine dependencies before the stub finder joins sys.meta_path, otherwise
# their lazily imported submodules get intercepted too.
for _name in ("numpy", "pandas", "pyarrow", "igraph", "tqdm", "tqdm.std", "filelock"):
    importlib.import_module(_name)

STUBBED = {"transformers", "torch", "openai", "tenacity", "litellm", "httpx", "vllm",
           "gritlm", "packaging", "nest_asyncio", "boto3", "scipy", "einops", "tiktoken",
           "networkx", "dspy"}


class _StubLoader(importlib.abc.Loader):
    def create_module(self, spec):
        module = types.ModuleType(spec.name)
        module.__path__ = []
        module.__getattr__ = lambda name: type(name, (), {"__init__": lambda *a, **k: None})
        return module

    def exec_module(self, module):
        pass


class _StubFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] not in STUBBED:
            return None
        return importlib.machinery.ModuleSpec(fullname, _StubLoader(), is_package=True)


sys.meta_path.append(_StubFinder())

from src.MemGraphRAG import MemGraphRAG  # noqa: E402
from src.Memory import ThreeLayerMemory  # noqa: E402
from src.utils.config_utils import BaseConfig  # noqa: E402
from src.utils.misc_utils import compute_mdhash_id, normalize_triple_entry  # noqa: E402

# src/__init__.py rebinds the name `MemGraphRAG` on the package from the submodule to
# the class, so the module object has to come out of sys.modules directly.
MGR = sys.modules["src.MemGraphRAG"]


def numpy_retrieve_knn(query_ids, key_ids, query_vecs, key_vecs, k=2047,
                       query_batch_size=1000, key_batch_size=10000):
    """Stand-in for src.utils.embed_utils.retrieve_knn, which requires torch."""
    if len(key_vecs) == 0:
        return {}
    queries = np.asarray(query_vecs, dtype=np.float32)
    keys = np.asarray(key_vecs, dtype=np.float32)
    queries /= np.linalg.norm(queries, axis=1, keepdims=True)
    keys /= np.linalg.norm(keys, axis=1, keepdims=True)
    similarity = queries @ keys.T
    top = min(k, keys.shape[0])
    results = {}
    for row, query_id in enumerate(query_ids):
        order = np.argsort(-similarity[row])[:top]
        results[query_id] = ([key_ids[i] for i in order], similarity[row][order].tolist())
    return results


class FakeEmbeddingModel:
    """Deterministic unit-norm vectors, so every run is reproducible."""

    def batch_encode(self, texts, **kwargs):
        if isinstance(texts, str):
            texts = [texts]
        vectors = []
        for text in texts:
            seed = int(hashlib.sha256(text.encode()).hexdigest()[:8], 16)
            vector = np.random.default_rng(seed).normal(size=32)
            vectors.append((vector / np.linalg.norm(vector)).astype(np.float32))
        return np.array(vectors)


def build_sample_memory():
    """Three passages and six facts, with deliberately skewed schema frequency."""
    passages = [
        "Alice works at Acme Corp in Berlin.",
        "Acme Corp was founded in 1999 in Berlin.",
        "Bob joined Acme Corp in 2005.",
    ]
    # (triple, ontology or None, passage indices). A None ontology models the case where
    # the ontology_extraction prompt came back with no usable triple.
    facts = [
        (("alice", "works at", "acme corp"), ("<PERSON>", "works at", "<ORG>"), [0]),
        (("acme corp", "located in", "berlin"), ("<ORG>", "located in", "<GPE>"), [0, 1]),
        (("acme corp", "founded in", "1999"), ("<ORG>", "founded in", "<DATE>"), [1]),
        (("bob", "joined", "acme corp"), ("<PERSON>", "joined", "<ORG>"), [2]),
        (("bob", "joined in", "2005"), ("<PERSON>", "joined in", "<DATE>"), [2]),
        (("alice", "colleague of", "bob"), None, [0, 2]),
    ]

    schema_rows, schema_to_idx, fact_rows = [], {}, []
    for idx, (triple, ontology, passage_indices) in enumerate(facts):
        if ontology is None:
            schema_idx = -1
        else:
            if ontology not in schema_to_idx:
                schema_to_idx[ontology] = len(schema_rows)
                schema_rows.append({"idx": len(schema_rows), "content": list(ontology),
                                    "frequency": 0, "embedding": None, "fact_indices": []})
            schema_idx = schema_to_idx[ontology]
        fact_rows.append({"idx": idx, "content": list(triple), "frequency": len(passage_indices),
                          "embedding": None, "schema_idx": schema_idx,
                          "passage_indices": passage_indices})

    for schema in schema_rows:
        owned = [f["idx"] for f in fact_rows if f["schema_idx"] == schema["idx"]]
        schema["fact_indices"] = owned
        schema["frequency"] = len(owned)

    passage_rows = [{"idx": i, "chunk_id": compute_mdhash_id(text, prefix="chunk-"),
                     "content": text, "embedding": None,
                     "fact_indices": [f["idx"] for f in fact_rows if i in f["passage_indices"]]}
                    for i, text in enumerate(passages)]

    return ThreeLayerMemory.from_dict({"schema_layer": schema_rows, "fact_layer": fact_rows,
                                       "passage_layer": passage_rows})


def section(title):
    print("\n" + "=" * 78)
    print(title)
    print("=" * 78)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--save-dir", default=os.path.join(tempfile.gettempdir(),
                                                           "memgraphrag_persistence_probe"))
    args = parser.parse_args()
    save_dir = os.path.abspath(args.save_dir)
    shutil.rmtree(save_dir, ignore_errors=True)

    config = BaseConfig(save_dir=save_dir, llm_name="probe-llm",
                        embedding_model_name="probe-embed", openie_mode="online",
                        ontology_filter_mode="percentile", ontology_filter_low_percent=20.0,
                        synonymy_edge_topk=5, synonymy_edge_sim_threshold=0.8)
    MGR._get_embedding_model_class = lambda **kw: (lambda **inner: FakeEmbeddingModel())
    MGR.retrieve_knn = numpy_retrieve_knn

    rag = MemGraphRAG(global_config=config)
    rag.embedding_model = FakeEmbeddingModel()
    for store in (rag.chunk_embedding_store, rag.entity_embedding_store, rag.fact_embedding_store):
        store.embedding_model = rag.embedding_model

    memory = build_sample_memory()

    section("1. Ontology filtering: facts follow their schema out the door")
    print(f"  before: {len(memory.schema_layer)} schemas, {len(memory.fact_layer)} facts")
    orphans = [f.content for f in memory.fact_layer if f.schema_idx < 0]
    print(f"  facts with schema_idx == -1 (no ontology was produced): {orphans}")
    filtered = rag.filter_memory_ontology(memory)
    print(f"  after : {len(filtered.schema_layer)} schemas, {len(filtered.fact_layer)} facts")
    survivors = {tuple(f.content) for f in filtered.fact_layer}
    removed = [f.content for f in memory.fact_layer if tuple(f.content) not in survivors]
    print(f"  removed without any warning: {removed}")

    section("2. Schema frequency after filtering")
    print("  extract_memory_schema sets frequency = sum of fact frequencies;")
    print("  filter_memory_ontology and _apply_memory_actions reset it to len(fact_indices).")
    for schema in filtered.schema_layer:
        print(f"    {tuple(schema.content)} -> frequency={schema.frequency} "
              f"len(fact_indices)={len(schema.fact_indices)}")

    section("3. Memory-derived graph composition")
    rag.chunk_embedding_store.insert_strings([p.content for p in filtered.passage_layer])
    graph = rag.build_memory_graph(filtered)
    for key, value in graph["stats"].items():
        print(f"  {key}: {value}")
    layers = {}
    for node in graph["nodes"]:
        layers.setdefault(node["layer"], []).append(str(node.get("content", "")))
    for layer, contents in sorted(layers.items()):
        print(f"  layer={layer:8s} n={len(contents)}: {sorted(contents)}")

    section("4. Everything the pipeline writes to disk")
    rag.install_memory_graph(graph)
    paths = rag.save_memory_graph(graph)
    for root, _, files in os.walk(save_dir):
        for name in sorted(files):
            full = os.path.join(root, name)
            print(f"  {os.path.relpath(full, save_dir):58s} {os.path.getsize(full):>9,d} B")
    identical = (open(rag._graphml_xml_file, "rb").read()
                 == open(paths["graphml"], "rb").read())
    print(f"\n  graph.graphml is byte-identical to memory_graph.graphml: {identical}")

    section("5. PPR seed mass on the type (schema) layer")
    entity_indices = [i for i, v in enumerate(rag.graph.vs) if v["layer"] == "type"]
    print(f"  type nodes in the retrieval graph: {len(entity_indices)}")
    print("  graph_search_with_fact_entities seeds phrase_weights (entity nodes) plus")
    print("  passage_weights (passage nodes); type nodes are never seeded.")
    entity_indices = [i for i, v in enumerate(rag.graph.vs) if v["layer"] == "entity"]
    seed = np.zeros(rag.graph.vcount())
    seed[entity_indices[0]] = 1.0
    scores = rag.graph.personalized_pagerank(vertices=range(rag.graph.vcount()), damping=0.5,
                                             directed=False, weights="weight", reset=seed,
                                             implementation="prpack")
    mass = {}
    for vertex, score in zip(rag.graph.vs, scores):
        mass[vertex["layer"]] = mass.get(vertex["layer"], 0.0) + score
    print(f"  seeding only entity '{rag.graph.vs[entity_indices[0]]['content']}' with mass 1.0:")
    for layer, value in sorted(mass.items()):
        print(f"    stationary mass on layer={layer:8s}: {value:.4f}")

    section("6. Vector stores")
    for label, store in (("chunk", rag.chunk_embedding_store),
                         ("entity", rag.entity_embedding_store),
                         ("fact", rag.fact_embedding_store)):
        print(f"  {label:6s} {os.path.relpath(store.filename, save_dir):50s} "
              f"{len(store.hash_ids)} rows")
    print("  no schema/ontology embedding store exists; brute-force numpy dot product,")
    print("  no ANN index is ever built.")

    section("7. A non-ASCII corpus on the way into memory")
    probe_non_ascii_corpus()

    print(f"\nArtifacts left in {save_dir}")


def probe_non_ascii_corpus():
    """misc_utils.text_processing keeps only [A-Za-z0-9 ], so CJK text does not survive.

    merge_openie_results stores the text_processing output as ``processed_triple``, and
    ThreeLayerMemory._triple_tuple_from_openie_item reads ``processed_triple`` first, so
    whatever OpenIE extracted is already gone before memory.json is written.
    """
    raw_triples = [
        ["北京市人民政府", "制定", "产业扶持政策"],
        ["小微企业", "适用", "增值税减免"],
        ["PPP项目", "纳入", "财政部项目库"],
        ["财政部", "管理", "项目库"],
    ]

    def as_merge_openie_results_would_store(triples):
        stored = []
        for triple in triples:
            record = normalize_triple_entry(triple)
            if record is None:
                continue
            stored.append({"fact_id": record["fact_id"], "processed_triple": record["triple"],
                           "triple_str": record["triple_str"], "raw_triple": triple})
        return stored

    docs = [
        {"idx": "chunk-0", "passage": "本市对小微企业实施增值税减免。",
         "extracted_triples": as_merge_openie_results_would_store(raw_triples[:2])},
        {"idx": "chunk-1", "passage": "PPP项目纳入财政部项目库。",
         "extracted_triples": as_merge_openie_results_would_store(raw_triples[2:])},
    ]

    print("  what merge_openie_results persists into openie_results_ner_<llm>.json:")
    for doc in docs:
        for entry in doc["extracted_triples"]:
            print(f"    raw={str(entry['raw_triple']):46s} processed_triple={entry['processed_triple']}")

    memory = ThreeLayerMemory()
    memory.build_from_raw_openie_results({"docs": docs})
    print("  fact layer that would reach memory.json:")
    for fact in memory.fact_layer:
        print(f"    idx={fact.idx} content={fact.content!r} frequency={fact.frequency}")


if __name__ == "__main__":
    main()
