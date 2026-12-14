#!/usr/bin/env python3
"""Dual-model citation gate: Snap 1.3 audits Savant's [DOC_ID:SECTION] tags.

For each citation in a Savant answer:
  1. resolve the cited passage in the archive pack (unresolved => red);
  2. ask Snap for a ``noul`` decision (does the passage support the claim?)
     and a ``score`` decision over unsupported / partial / supported;
  3. turn the two into a Grounding Confidence Badge.

Badge rule (per citation):
  green  support >= 0.8 and normalized score >= 0.75
  amber  support >= 0.5
  red    otherwise, or the citation does not exist in the pack

Usage:
    python scripts/citation_gate.py --result /tmp/bench.jsonl --pack 3500k
    python scripts/citation_gate.py --result run.jsonl --pack 3500k --out gate.json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from subq_client import SubqClient

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "data" / "packs"

QUESTIONS: dict[str, dict[str, Any]] = {
    "supported": {
        "type": "noul",
        "instructions": "Does the cited passage support the claim?",
        "criteria": {
            "true": "The passage states or directly implies the claim",
            "false": (
                "The passage is unrelated, contradicts the claim, or only shares "
                "topic words"
            ),
        },
    },
    "confidence": {
        "type": "score",
        "instructions": "How well does the cited passage support the claim?",
        "criteria": ["unsupported", "partially supported", "supported"],
    },
}


def load_passages(pack: str, counterfactual: bool = False) -> dict[str, str]:
    if counterfactual:
        path = PACKS / "counterfactual" / f"pack-{pack}.jsonl"
    else:
        topic = ROOT / "data" / "topics" / f"{pack}.jsonl"
        shelf = ROOT / "data" / "shelves" / f"{pack}.jsonl"
        if topic.exists():
            path = topic
        elif shelf.exists():
            path = shelf
        else:
            path = PACKS / f"pack-{pack}.jsonl"
    if not path.exists():
        raise SystemExit(f"missing {path}")
    passages: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        record = json.loads(line)
        passages[f"{record['doc_id']}:{record['section']}"] = record["text"]
    return passages


def badge(support: float, normalized_score: float) -> str:
    if support >= 0.8 and normalized_score >= 0.75:
        return "green"
    if support >= 0.5:
        return "amber"
    return "red"


def gate_citation(
    client: SubqClient, claim: str, citation: str, passage: str
) -> dict[str, Any]:
    doc_id, _, section = citation.partition(":")
    response = client.systemone(
        state={"claim": claim, "citation": f"[{doc_id}:{section}] {passage}"},
        questions=QUESTIONS,
    )
    answers = response["answers"]
    noul = float(answers["supported"]["noul"])
    # noul is the documented P(yes) for "does the passage support the claim".
    support = round(noul, 4)
    legend = answers["confidence"].get("legend") or {}
    levels = max(1, len(legend) - 1)
    normalized = round(float(answers["confidence"]["score"]) / levels, 4)
    return {
        "citation": citation,
        "resolved": True,
        "passage_preview": passage[:160],
        "support": support,
        "noul": noul,
        "score": answers["confidence"]["score"],
        "normalized_score": normalized,
        "snap_confidence": answers["confidence"].get("confidence"),
        "probabilities": answers["confidence"].get("probabilities"),
        "badge": badge(support, normalized),
        "usage": response.get("usage"),
    }


def claim_for(answer: str, citation: str) -> str:
    """The local claim a citation is attached to, not the whole answer.

    A long synthesis cites different passages for different sentences; judging
    each passage against the entire answer unfairly lowers support.
    """
    tag = f"[{citation}]"
    sentences = re.split(r"(?<=[.!?])\s+", answer.strip())
    for sentence in sentences:
        if tag in sentence:
            claim = sentence.replace(tag, "")
            return re.sub(r"\s+([.,;:!?])", r"\1", claim).strip()
    return answer


def aggregate_badge(results: list[dict[str, Any]]) -> str:
    """Summary badge: a single weak citation should not erase 19 strong ones,
    but an unresolved citation is fatal and weak ones stay visible per row."""
    if not results:
        return "red"
    if any(not result["resolved"] for result in results):
        return "red"
    strong = sum(
        1
        for result in results
        if result["support"] >= 0.75 and result["normalized_score"] >= 0.6
    )
    if strong == len(results):
        return "green"
    weak = sum(1 for result in results if result["support"] < 0.5)
    if weak / len(results) <= 0.25:
        return "amber"
    return "red"


def gate_answer(
    client: SubqClient, answer: str, citations: list[str], passages: dict[str, str]
) -> dict[str, Any]:
    results = []
    for citation in dict.fromkeys(citations):
        passage = passages.get(citation)
        if passage is None:
            results.append(
                {
                    "citation": citation,
                    "resolved": False,
                    "badge": "red",
                    "reason": "citation not found in pack",
                }
            )
            continue
        results.append(gate_citation(client, claim_for(answer, citation), citation, passage))
    resolved = [result for result in results if result["resolved"]]
    aggregate = aggregate_badge(results)
    return {
        "aggregate_badge": aggregate,
        "citations": len(results),
        "resolved": len(resolved),
        "min_support": min((r["support"] for r in resolved), default=0.0),
        "mean_support": round(
            sum(r["support"] for r in resolved) / len(resolved), 4
        )
        if resolved
        else 0.0,
        "results": results,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True, help="benchmark JSONL")
    parser.add_argument("--index", type=int, default=0, help="record index to gate")
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--counterfactual", action="store_true")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    records = [
        json.loads(line)
        for line in args.result.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    record = records[args.index]
    citations = record.get("citations") or []
    if not citations:
        raise SystemExit("record has no citations to gate")

    passages = load_passages(args.pack, counterfactual=args.counterfactual)
    gate = gate_answer(SubqClient(), record["answer"], citations, passages)
    gate["query_id"] = record.get("query_id")
    gate["arm"] = record.get("arm")
    gate["pack"] = record.get("pack")

    output = json.dumps(gate, indent=2, ensure_ascii=False)
    if args.out:
        args.out.write_text(output + "\n", encoding="utf-8")
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        print(output)
    print(
        f"[gate] {gate['aggregate_badge']} "
        f"({gate['resolved']}/{gate['citations']} citations resolved, "
        f"min support {gate['min_support']:.2f})",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
