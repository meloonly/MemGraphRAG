"""Regression tests for entity/triple normalization across scripts."""

import re

import pytest

from src.Memory import ThreeLayerMemory
from src.utils.misc_utils import count_word_chars, normalize_triple_entry, text_processing

ASCII_SAMPLES = [
    "Radio City",
    "PlanetRadiocity.com",
    "High-Tech Enterprise Regulation",
    "MOST",
    "3 July 2001",
    "$5M (approx.)",
    "already lower case",
    "snake_case_name",
    "  padded  ",
    "",
]

CJK_ENTITIES = [
    "教育部",
    "国务院办公厅",
    "高新技术企业认定管理办法",
    "深圳市科技创新委员会",
]


def legacy_text_processing(text):
    """The pre-fix implementation, kept as the ASCII compatibility oracle."""
    return re.sub("[^A-Za-z0-9 ]", " ", text.lower()).strip()


def legacy_count_word_chars(text):
    return len(re.sub("[^A-Za-z0-9]", "", text))


@pytest.mark.parametrize("sample", ASCII_SAMPLES)
def test_ascii_normalization_is_unchanged(sample):
    """Fact ids of existing English indexes must stay stable."""
    assert text_processing(sample) == legacy_text_processing(sample)


@pytest.mark.parametrize("sample", ASCII_SAMPLES)
def test_ascii_word_char_count_is_unchanged(sample):
    assert count_word_chars(sample) == legacy_count_word_chars(sample)


@pytest.mark.parametrize("entity", CJK_ENTITIES)
def test_cjk_entities_survive_normalization(entity):
    assert text_processing(entity) == entity


@pytest.mark.parametrize("entity", CJK_ENTITIES)
def test_cjk_entities_clear_the_synonymy_length_gate(entity):
    assert count_word_chars(entity) > 2


def test_cjk_punctuation_is_still_stripped():
    assert text_processing("教育部、科技部") == "教育部 科技部"


def test_runs_of_punctuation_are_not_collapsed():
    """Each punctuation character becomes its own space, as in the ASCII path."""
    assert text_processing("《管理办法》（试行）") == "管理办法  试行"
    assert legacy_text_processing("(Regulation) [draft]") == "regulation   draft"
    assert text_processing("(Regulation) [draft]") == "regulation   draft"


def test_mixed_script_normalization():
    assert text_processing("深圳市 A-Level 试点") == "深圳市 a level 试点"


def test_distinct_cjk_triples_keep_distinct_fact_ids():
    triples = [
        ["教育部", "发布", "高新技术企业认定管理办法"],
        ["科技部", "负责实施", "高新技术企业认定管理办法"],
        ["国务院办公厅", "印发", "关于促进创新的若干意见"],
    ]
    fact_ids = {normalize_triple_entry(triple)["fact_id"] for triple in triples}
    assert len(fact_ids) == len(triples)


def test_cjk_corpus_populates_the_fact_layer():
    docs = [
        {
            "idx": "chunk-1",
            "passage": "教育部发布了高新技术企业认定管理办法，由科技部负责实施。",
            "extracted_triples": [
                normalize_triple_entry(["教育部", "发布", "高新技术企业认定管理办法"]),
                normalize_triple_entry(["科技部", "负责实施", "高新技术企业认定管理办法"]),
            ],
        },
        {
            "idx": "chunk-2",
            "passage": "国务院办公厅印发关于促进创新的若干意见。",
            "extracted_triples": [
                normalize_triple_entry(["国务院办公厅", "印发", "关于促进创新的若干意见"]),
            ],
        },
    ]

    memory = ThreeLayerMemory()
    memory.build_from_raw_openie_results({"docs": docs})

    assert len(memory.fact_layer) == 3
    assert len(memory.passage_layer) == 2

    entities = {fact.content[0] for fact in memory.fact_layer}
    entities |= {fact.content[2] for fact in memory.fact_layer}
    assert "" not in entities
    assert "教育部" in entities
