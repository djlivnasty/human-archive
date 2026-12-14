#!/usr/bin/env python3
"""Turn an author-attribution ranking into a gated ledger hypothesis.

Runs the parallel-attribution primitive, takes the top named author, and gates
the claim that the target's closest authorial parallel is that author, using
the target section plus the author's best parallel passages as evidence.

    python scripts/attribute_to_hypothesis.py --citation VC-PHERC1667:col.18 --english-only
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from attribute_author import rank_authors
from citation_gate import gate_answer, load_passages
from subq_client import SubqClient

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "web" / "data" / "hypotheses"

STATUS = {"green": "supported", "amber": "contested", "red": "unresolved"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--citation", required=True)
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--method", default="dense", choices=("bm25", "dense"))
    parser.add_argument("--english-only", action="store_true")
    parser.add_argument("--id", default=None)
    args = parser.parse_args(argv)

    ranking = rank_authors(
        args.citation,
        pack=args.pack,
        method=args.method,
        english_only=args.english_only,
        top=6,
    )
    candidate = next(
        (
            item
            for item in ranking["candidates"]
            if item["named"] and item["examples"]
        ),
        None,
    )
    if candidate is None:
        raise SystemExit("no named author with parallel examples was found")

    citations = [args.citation, *candidate["examples"][:2]]
    passages = load_passages(args.pack)
    missing = [citation for citation in citations if citation not in passages]
    if missing:
        raise SystemExit(f"citations not in {args.pack}: {missing}")

    claim = (
        f"The argument of {args.citation} has a substantive parallel in "
        f"{candidate['author']}."
    )
    gate = gate_answer(SubqClient(), claim, citations, passages)

    hypothesis_id = args.id or "H-ATTR-" + (
        args.citation.split(":")[0].split("-")[-1]
        + "-"
        + args.citation.split(":")[1].replace(".", "").replace("#", "")
    ).upper()
    entry = {
        "id": hypothesis_id,
        "title": f"{args.citation}: a parallel in {candidate['author']}",
        "claim": claim,
        "query": f"Which author is the closest parallel to {args.citation}?",
        "status": STATUS.get(gate["aggregate_badge"], "unresolved"),
        "badge": gate["aggregate_badge"],
        "confidence": {"min": gate["min_support"], "mean": gate["mean_support"]},
        "citations": [
            {
                "citation": result["citation"],
                "resolved": result["resolved"],
                "badge": result["badge"],
                "support": result.get("support"),
                "passage": passages.get(result["citation"]),
            }
            for result in gate["results"]
        ],
        "unresolved": [
            result["citation"] for result in gate["results"] if not result["resolved"]
        ],
        "metrics": {},
        "provenance": (
            f"attribution-generated hypothesis ({args.method}"
            f"{', english-only' if args.english_only else ''}); "
            f"ranking score {candidate['score']}; citations audited by subq-snap-1.3"
        ),
        "pack": args.pack,
    }
    OUTPUT.mkdir(parents=True, exist_ok=True)
    (OUTPUT / f"{hypothesis_id}.json").write_text(
        json.dumps(entry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"{hypothesis_id}: {gate['aggregate_badge']} "
        f"(min {gate['min_support']:.2f}, mean {gate['mean_support']:.2f}) "
        f"-> {OUTPUT / (hypothesis_id + '.json')}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
