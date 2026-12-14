#!/usr/bin/env python3
"""Unit tests for the citation gate (no network).

    python scripts/test_gate.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import citation_gate as cg


class FakeClient:
    def systemone(self, *, state, questions):  # noqa: ANN001
        return {
            "answers": {
                "supported": {"type": "noul", "noul": 0.9},
                "confidence": {
                    "type": "score",
                    "score": 2,
                    "legend": {"0": "unsupported", "1": "partial", "2": "supported"},
                    "probabilities": {"0": 0.05, "1": 0.1, "2": 0.85},
                    "confidence": 0.9,
                },
            },
            "usage": {"input_tokens": 50, "output_tokens": 0},
        }


class BadgeTests(unittest.TestCase):
    def test_thresholds(self) -> None:
        self.assertEqual(cg.badge(0.9, 0.8), "green")
        self.assertEqual(cg.badge(0.9, 0.5), "amber")
        self.assertEqual(cg.badge(0.4, 0.9), "red")


class GateTests(unittest.TestCase):
    def test_claim_is_the_citing_sentence(self) -> None:
        answer = (
            "The Greeks explained it naturally [D:1]. "
            "The Assyrians performed a ritual [D:2]."
        )
        self.assertEqual(cg.claim_for(answer, "D:1"), "The Greeks explained it naturally.")
        self.assertEqual(cg.claim_for(answer, "D:2"), "The Assyrians performed a ritual.")

    def test_aggregate_tolerates_a_few_weak_citations(self) -> None:
        strong = {
            "resolved": True,
            "support": 0.9,
            "normalized_score": 0.9,
            "badge": "green",
        }
        weak = {
            "resolved": True,
            "support": 0.2,
            "normalized_score": 0.2,
            "badge": "red",
        }
        self.assertEqual(cg.aggregate_badge([strong] * 19 + [weak] * 5), "amber")
        self.assertEqual(cg.aggregate_badge([strong] * 24), "green")
        self.assertEqual(cg.aggregate_badge([strong] * 10 + [weak] * 10), "red")
        self.assertEqual(
            cg.aggregate_badge([{**strong, "resolved": False}]), "red"
        )

    def test_resolved_citation_is_green(self) -> None:
        gate = cg.gate_answer(FakeClient(), "claim", ["D:1"], {"D:1": "passage"})
        self.assertEqual(gate["aggregate_badge"], "green")
        self.assertEqual(gate["resolved"], 1)
        self.assertAlmostEqual(gate["min_support"], 0.9)

    def test_unresolved_citation_is_red(self) -> None:
        gate = cg.gate_answer(FakeClient(), "claim", ["MISSING:1"], {})
        self.assertEqual(gate["aggregate_badge"], "red")
        self.assertEqual(gate["resolved"], 0)
        self.assertFalse(gate["results"][0]["resolved"])

    def test_duplicate_citations_gated_once(self) -> None:
        gate = cg.gate_answer(FakeClient(), "claim", ["D:1", "D:1"], {"D:1": "passage"})
        self.assertEqual(gate["citations"], 1)


if __name__ == "__main__":
    unittest.main()
