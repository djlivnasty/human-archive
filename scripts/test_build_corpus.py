#!/usr/bin/env python3
"""Unit tests for corpus packing, source ordering, and the counterfactual swap.

    python scripts/test_build_corpus.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_corpus as bc
from make_counterfactual import (
    compile_swap,
    load_mapping,
    swap_sections,
    swap_text,
    validate_mapping,
    verify_mapped_against_corpus,
    verify_swapped,
)

def make_sections(count: int = 40) -> list[bc.Section]:
    return [
        bc.Section(f"DOC-{i:03d}", "1", f"token {i} " * (i + 5), "s", "MIT")
        for i in range(count)
    ]


SPEC = bc.SourceSpec("s", 1, "MIT", "text", ("x",))


class PackTests(unittest.TestCase):
    def test_nested_prefixes_and_targets(self) -> None:
        ordered = bc.weighted_order(make_sections(), (SPEC,))
        targets = {"small": 100, "medium": 500, "large": 1000}
        packs = bc.pack_chain(ordered, targets)
        for name, target in targets.items():
            self.assertLessEqual(sum(tokens for _, tokens in packs[name]), target)
        self.assertEqual(
            [section for section, _ in packs["small"]],
            [section for section, _ in packs["medium"]][: len(packs["small"])],
        )
        self.assertEqual(
            [section for section, _ in packs["medium"]],
            [section for section, _ in packs["large"]][: len(packs["medium"])],
        )

    def test_order_is_token_proportional(self) -> None:
        first = [bc.Section(f"A-{i}", "1", "x " * 20, "a", "MIT") for i in range(10)]
        second = [bc.Section(f"B-{i}", "1", "x " * 20, "b", "MIT") for i in range(5)]
        spec_a = bc.SourceSpec("a", 2, "MIT", "text", ("x",))
        spec_b = bc.SourceSpec("b", 1, "MIT", "text", ("x",))
        order = bc.weighted_order(first + second, (spec_a, spec_b))
        counts = {"a": 0, "b": 0}
        for section in order[:12]:
            counts[section.source] += 1
        self.assertEqual(counts, {"a": 8, "b": 4})  # 2:1 target ratio

    def test_documents_are_interleaved_not_prefix_grouped(self) -> None:
        import hashlib

        docs = ["AAA", "BBB", "CCC"]
        sections = [
            bc.Section(doc, str(index), "x", "s", "MIT")
            for doc in docs
            for index in range(2)
        ]
        order = bc.weighted_order(sections, (SPEC,))
        expected = sorted(docs, key=lambda doc: hashlib.sha256(doc.encode()).hexdigest())
        self.assertEqual(
            [section.doc_id for section in order],
            [doc for doc in expected for _ in range(2)],
        )

    def test_duplicate_loci_are_disambiguated(self) -> None:
        sections = [
            bc.Section("D", "choral.1", text, "s", "MIT")
            for text in ("a", "b", "c")
        ]
        self.assertEqual(
            [section.section for section in bc.unique_loci(sections)],
            ["choral.1", "choral.1#2", "choral.1#3"],
        )

    def test_render_is_tagged(self) -> None:
        section = bc.Section("PER-TLG0012-001-ENG1", "1.1", "text", "s", "MIT")
        self.assertEqual(section.render(), "[PER-TLG0012-001-ENG1:1.1] text")


class SwapTests(unittest.TestCase):
    mapping = {"Plato": "Diodes", "Athens": "Quorin"}

    def test_case_preserving(self) -> None:
        swap = compile_swap(self.mapping)
        self.assertEqual(
            swap_text("Plato in Athens. PLATO in ATHENS.", swap, self.mapping),
            "Diodes in Quorin. DIODES in QUORIN.",
        )

    def test_word_boundaries(self) -> None:
        swap = compile_swap(self.mapping)
        self.assertEqual(swap_text("Platonism", swap, self.mapping), "Platonism")

    def test_sections_preserve_identity(self) -> None:
        original = [bc.Section("D-1", "2", "Plato", "s", "MIT")]
        swapped = swap_sections(original, self.mapping)
        self.assertEqual((swapped[0].doc_id, swapped[0].section), ("D-1", "2"))
        self.assertEqual(swapped[0].text, "Diodes")
        verify_swapped(original, swapped, self.mapping)

    def test_residual_detected(self) -> None:
        original = [bc.Section("D-1", "2", "Plato", "s", "MIT")]
        swapped = [bc.Section("D-1", "2", "Plato and Diodes", "s", "MIT")]
        with self.assertRaises(ValueError):
            verify_swapped(original, swapped, self.mapping)

    def test_collision_rejected(self) -> None:
        with self.assertRaises(ValueError):
            validate_mapping({"Plato": "Athens", "Athens": "Quorin"})

    def test_mapping_against_corpus(self) -> None:
        corpus = [bc.Section("D-1", "1", "we visited Quorin", "s", "MIT")]
        with self.assertRaises(ValueError):
            verify_mapped_against_corpus(self.mapping, corpus)

    def test_shipped_mapping_is_valid(self) -> None:
        mapping = load_mapping(bc.ROOT / "data" / "counterfactual_entities.json")
        self.assertGreater(len(mapping), 10)


class LoaderTests(unittest.TestCase):
    def test_locus_strips_cts_urn(self) -> None:
        self.assertEqual(bc._locus("urn:cts:greekLit:tlg0061.tlg001.perseus-eng1.1.2"), "1.2")
        self.assertIsNone(bc._locus("tlg0061.tlg001.perseus-eng1"))
        self.assertEqual(bc._locus("2"), "2")

    def test_long_sections_are_split(self) -> None:
        pieces = list(bc._split_text("word " * 20_000, limit=100))
        self.assertGreater(len(pieces), 1)
        self.assertTrue(all(bc.count_tokens(piece) <= 130 for piece in pieces))

    def test_doc_id_is_neutral(self) -> None:
        doc_id = bc.tei_doc_id(Path("tlg0061.tlg001.perseus-eng1.xml"), "PER")
        self.assertEqual(doc_id, "PER-TLG0061-001-ENG1")
        self.assertNotIn("HOMER", doc_id)


if __name__ == "__main__":
    unittest.main()
