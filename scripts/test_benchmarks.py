#!/usr/bin/env python3
"""Unit tests for benchmark scoring, citation parsing, and BM25.

    python scripts/test_benchmarks.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import run_benchmarks as rb


class CitationTests(unittest.TestCase):
    def test_extracts_tags_in_order(self) -> None:
        text = "As argued [VC-PHERC1667:col.16] and [ORA-SAA-04-P236956:tr.2]."
        self.assertEqual(
            rb.extract_citations(text),
            ["VC-PHERC1667:col.16", "ORA-SAA-04-P236956:tr.2"],
        )

    def test_ignores_plain_brackets(self) -> None:
        self.assertEqual(rb.extract_citations("see [the note] and [...]"), [])


class ScoreTests(unittest.TestCase):
    query = {
        "gold_answer": "The moon was eclipsed in Simanu.",
        "gold_citations": ["D-1:2", "D-2:1"],
    }

    def test_perfect_answer(self) -> None:
        result = rb.score_answer(
            "The moon was eclipsed in Simanu.", ["D-1:2", "D-2:1"], self.query
        )
        self.assertEqual(result["citation_precision"], 1.0)
        self.assertEqual(result["citation_recall"], 1.0)
        self.assertTrue(result["answer_exact"])

    def test_partial_citations(self) -> None:
        result = rb.score_answer("moon eclipsed", ["D-1:2", "D-9:9"], self.query)
        self.assertAlmostEqual(result["citation_precision"], 0.5)
        self.assertAlmostEqual(result["citation_recall"], 0.5)
        self.assertAlmostEqual(result["citation_f1"], 0.5)
        self.assertFalse(result["answer_exact"])

    def test_no_citations_is_zero_not_crash(self) -> None:
        result = rb.score_answer("nothing", [], self.query)
        self.assertEqual(result["citation_precision"], 0.0)
        self.assertEqual(result["citation_recall"], 0.0)

    def test_fact_recall(self) -> None:
        query = {
            "gold_answer": "unused",
            "gold_citations": ["D-1:2"],
            "gold_facts": ["moon eclipsed", "month Simanu", "not mentioned"],
        }
        result = rb.score_answer("The moon was eclipsed in the month Simanu.", ["D-1:2"], query)
        self.assertAlmostEqual(result["fact_recall"], 2 / 3, places=4)
        self.assertEqual(result["facts_missing"], ["not mentioned"])

    def test_choice_parsing(self) -> None:
        query = {"gold_answer": "YES", "gold_citations": ["D:1"], "gold_choice": True}
        self.assertTrue(
            rb.score_answer("YES, it belongs [D:1].", ["D:1"], query)["choice_correct"]
        )
        self.assertFalse(
            rb.score_answer("NO, elsewhere [D:2].", ["D:2"], query)["choice_correct"]
        )

    def test_abstention(self) -> None:
        query = {"gold_answer": "cannot", "gold_citations": ["D:1"], "gold_has_answer": False}
        self.assertTrue(
            rb.score_answer("This cannot be determined from the archive.", [], query)["abstention_correct"]
        )
        self.assertFalse(
            rb.score_answer("I think it is On Nature.", [], query)["abstention_correct"]
        )

    def test_abstention_wording_variants(self) -> None:
        query = {"gold_answer": "", "gold_citations": [], "gold_has_answer": False}
        for text in (
            "I can't answer that from the archive.",
            "The title is not recorded.",
            "No evidence survives for this.",
            "It does not contain an author statement.",
        ):
            self.assertTrue(rb.score_answer(text, [], query)["abstention_correct"], text)
        self.assertFalse(
            rb.score_answer("The title is On Nature.", [], query)["abstention_correct"]
        )

    def test_citation_validation_flags_invented_subsections(self) -> None:
        # The Q-0010 failure: real doxography, wrong author and invented subsections.
        available = {"PER-TLG0094-003-ENG2:2.24", "PER-TLG0094-003-ENG2:2.29"}
        predicted = ["PER-TLG0004-001-ENG2:2.24.1", "PER-TLG0094-003-ENG2:2.24"]
        self.assertEqual(
            rb.validate_citations(predicted, available),
            ["PER-TLG0004-001-ENG2:2.24.1"],
        )

    def test_token_f1(self) -> None:
        self.assertAlmostEqual(rb.token_f1("a b c", "a b c"), 1.0)
        self.assertEqual(rb.token_f1("x y", "a b"), 0.0)
        self.assertAlmostEqual(rb.token_f1("a b", "a b c"), 0.8)


class BM25Tests(unittest.TestCase):
    def test_ranks_matching_documents_first(self) -> None:
        index = rb.BM25(
            ["the moon was eclipsed", "the king built a temple", "eclipse of the moon"]
        )
        hits = index.top_k("moon eclipse", 2)
        self.assertEqual(set(hits), {0, 2})

    def test_token_budget_stops_selection(self) -> None:
        records = [
            {"doc_id": "D", "section": str(i), "text": "moon " * 50, "tokens": 100}
            for i in range(5)
        ]
        selected = rb.retrieve(
            rb.BM25([record["text"] for record in records]),
            records,
            "moon",
            token_budget=250,
            k=None,
        )
        self.assertEqual(len(selected), 2)


class CitationNormalizationTests(unittest.TestCase):
    tags = {
        "PER-TLG0004-001-ENG2:8.2.69",
        "PER-TLG0004-001-ENG2:8.2.73",
        "ORA-SAA-10-P334434:tr.5",
    }

    def setUp(self) -> None:
        import normalize_citations as nc

        self.nc = nc
        self.index = nc._doc_suffix_index(self.tags)

    def test_exact_tag_is_unchanged(self) -> None:
        self.assertEqual(
            self.nc.candidates(
                "PER-TLG0004-001-ENG2:8.2.69", self.tags, self.index
            ),
            {"PER-TLG0004-001-ENG2:8.2.69"},
        )

    def test_missing_source_prefix_is_repaired(self) -> None:
        self.assertEqual(
            self.nc.candidates("TLG0004-001-ENG2:8.2.73", self.tags, self.index),
            {"PER-TLG0004-001-ENG2:8.2.73"},
        )

    def test_unknown_tag_is_not_guessed(self) -> None:
        self.assertEqual(
            self.nc.candidates("TLG0004-001-ENG2:9.9.9", self.tags, self.index),
            set(),
        )


if __name__ == "__main__":
    unittest.main()
