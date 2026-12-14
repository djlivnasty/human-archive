#!/usr/bin/env python3
"""Doctrine-attribution collation across the doxography shelf.

Reads the whole Diogenes / Pseudo-Plutarch / Plutarch shelf in one Savant
request and asks for the strongest attribution conflicts, with exact
citations. Saves the answer and usage, then optionally gates the citations.

    python research/doxography/run_doxography.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import extract_citations, load_pack, render, validate_citations
from subq_client import SubqClient, build_messages, cached_tokens, message_text

OUTPUT = Path(__file__).resolve().parent / "result.json"
SHELF = "doxography"

SYSTEM = (
    "You are a source-critical classicist. Read the whole shelf. Identify doctrines "
    "where the sources disagree: the same view attributed to different philosophers, "
    "incompatible accounts of one philosopher, or a quotation that appears in one "
    "source but is attributed elsewhere in another. For each case give the doctrine, "
    "each source's attribution with an exact [DOC_ID:SECTION] citation, whether the "
    "accounts are independent or likely share a source, and your confidence. Never "
    "invent a quotation or a citation. If the sources agree, say so."
)
QUERY = (
    "Collate the doctrines in this shelf. Find up to eight strongest attribution "
    "conflicts between the sources, quote them exactly, and rank them by how likely "
    "they are to reflect a real disagreement rather than a compiler's error or an "
    "editorial convention. Keep each entry short."
)
CROSS_QUERY = (
    "Compare the two compilers in this shelf, Diogenes Laertius and Pseudo-Plutarch. "
    "For each philosophical doctrine, report cases where they attribute the same view "
    "to different philosophers, or give incompatible accounts of the same philosopher. "
    "Quote both passages exactly with [DOC_ID:SECTION] citations, name the philosophers "
    "involved, and say whether the disagreement is likely a real source conflict or a "
    "compiler's error. Up to eight cases, shortest form."
)
PLATO_QUERY = (
    "Compare what Plato's own dialogues in this shelf say with what Diogenes Laertius "
    "and Pseudo-Plutarch attribute to him. Find up to eight cases where a doctrine, "
    "saying or biographical detail attributed to Plato by the later testimony cannot "
    "be found in Plato's writings here, or where Plato's writings contain a position "
    "the doxographers omit or contradict. Quote both sides exactly with "
    "[DOC_ID:SECTION] citations, and for each say whether it is likely a later "
    "misattribution, a genuine oral teaching, or an omission in this sample. "
    "Shortest form."
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--effort", default="high", choices=("low", "high", "max"))
    parser.add_argument("--mode", default="collation", choices=("collation", "cross-compiler", "plato-testimony"))
    parser.add_argument("--shelf", default=None, help="shelf name (default depends on mode)")
    args = parser.parse_args(argv)

    modes = {
        "collation": ("doxography", QUERY, OUTPUT),
        "cross-compiler": ("doxography", CROSS_QUERY, OUTPUT.with_name("result-cross-compiler.json")),
        "plato-testimony": ("plato-testimony", PLATO_QUERY, OUTPUT.with_name("result-plato-testimony.json")),
    }
    shelf, query, output = modes[args.mode]
    if args.shelf:
        shelf = args.shelf

    records = load_pack(shelf)
    archive = render(records)
    messages = build_messages(SYSTEM, archive, query)
    response = SubqClient().chat(
        messages,
        reasoning_effort=args.effort,
        max_tokens=64_000,
        input_tokens=sum(int(record.get("tokens", 0)) for record in records),
        prompt_cache_key=f"shelf:{shelf}",
        metadata={"run": "doxography-collation", "shelf": shelf},
    )
    answer = message_text(response) or ""
    citations = extract_citations(answer)
    available = {f"{record['doc_id']}:{record['section']}" for record in records}
    invalid = validate_citations(citations, available)
    payload = {
        "shelf": shelf,
        "effort": args.effort,
        "answer": answer,
        "citations": citations,
        "invalid_citations": invalid,
        "usage": response.get("usage"),
        "cached_tokens": cached_tokens(response),
    }
    output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(answer)
    print(
        f"\n[summary] prompt={payload['usage'].get('prompt_tokens')} "
        f"cached={payload['cached_tokens']} citations={len(citations)} "
        f"invalid={len(invalid)} -> {output}",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
