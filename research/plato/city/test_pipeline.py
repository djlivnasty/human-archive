#!/usr/bin/env python3
"""Unit tests for the CITY THAT FORGOT PLATO pipeline.

    python research/plato/city/test_pipeline.py
"""

from __future__ import annotations

import unittest

from pipeline import (
    is_plato,
    norm_ws,
    parse_json_object,
    partition,
    validate_evidence,
    validate_findings,
)


class ValidationTests(unittest.TestCase):
    def test_quote_must_be_verbatim(self):
        passages = {"A:1": "The soul is immortal and moves itself."}
        kept, rejected = validate_evidence(
            [
                {"passage_id": "A:1", "person_discussed": "Plato", "quote": "the soul is immortal"},
                {"passage_id": "A:1", "person_discussed": "Plato", "quote": "the soul is mortal"},
                {"passage_id": "B:9", "person_discussed": "Plato", "quote": "anything"},
            ],
            passages,
        )
        self.assertEqual(len(kept), 1)
        self.assertEqual(kept[0]["quote"], "the soul is immortal")
        self.assertEqual(len(rejected), 2)
        reasons = {item["reason"] for item in rejected}
        self.assertIn("quote not found verbatim", reasons)
        self.assertIn("passage id not in eligible archive", reasons)

    def test_duplicate_evidence_is_kept_once(self):
        passages = {"A:1": "One and the dyad."}
        item = {"passage_id": "A:1", "quote": "One and the dyad"}
        kept, _ = validate_evidence([item, dict(item)], passages)
        self.assertEqual(len(kept), 1)

    def test_invalid_status_and_slot_are_coerced(self):
        findings, rejected, central = validate_findings(
            {
                "findings": [
                    {
                        "slot": "not-a-slot",
                        "claim": "x",
                        "status": "made-up",
                        "evidence": [],
                    }
                ],
                "central_question": {"status": "made-up", "answer": "a", "why": "b"},
            },
            {},
        )
        self.assertEqual(findings[0]["slot"], "other")
        self.assertFalse(findings[0]["slot_valid"])
        self.assertEqual(findings[0]["status"], "unresolved")
        self.assertFalse(findings[0]["status_valid"])
        self.assertEqual(central["status"], "unresolved")
        self.assertEqual(rejected, [])


class CorpusTests(unittest.TestCase):
    def test_partition_excludes_plato(self):
        records = [
            {"doc_id": "PER-TLG0059-023-ENG2", "section": "1", "text": "x", "tokens": 1},
            {"doc_id": "PER-TLG0004-001-ENG2", "section": "1", "text": "y", "tokens": 2},
        ]
        everything, surviving = partition(records)
        self.assertEqual(len(everything), 2)
        self.assertEqual(len(surviving), 1)
        self.assertTrue(is_plato(records[0]))
        self.assertFalse(is_plato(records[1]))

    def test_norm_ws(self):
        self.assertEqual(norm_ws("  a\n b\t c "), "a b c")


class ParsingTests(unittest.TestCase):
    def test_fenced_json(self):
        self.assertEqual(parse_json_object('```json\n{"a": 1}\n```'), {"a": 1})

    def test_json_with_prose_around_it(self):
        self.assertEqual(parse_json_object('Here it is: {"a": {"b": 2}} thanks'), {"a": {"b": 2}})

    def test_unbalanced_json_raises(self):
        with self.assertRaises(ValueError):
            parse_json_object('{"a": 1')


if __name__ == "__main__":
    unittest.main(verbosity=2)
