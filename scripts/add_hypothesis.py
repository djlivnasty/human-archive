#!/usr/bin/env python3
"""Gate curated hypotheses and write ledger entries.

Specs live in data/hypotheses.jsonl; each becomes
web/data/hypotheses/<id>.json with a Snap audit per citation.

    python scripts/add_hypothesis.py
    python scripts/add_hypothesis.py --only H-ARISTO
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from citation_gate import aggregate_badge, gate_answer, load_passages
from subq_client import SubqClient

ROOT = Path(__file__).resolve().parents[1]
SPECS = ROOT / "data" / "hypotheses.jsonl"
OUTPUT = ROOT / "web" / "data" / "hypotheses"

STATUS = {"green": "supported", "amber": "contested", "red": "unresolved"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--specs", type=Path, default=SPECS)
    parser.add_argument("--only", default=None)
    args = parser.parse_args(argv)

    specs = [
        json.loads(line)
        for line in args.specs.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    client = SubqClient()
    passages_cache: dict[str, dict[str, str]] = {}

    for spec in specs:
        if args.only and spec["id"] != args.only:
            continue
        pack = spec.get("pack", "3500k")
        if pack not in passages_cache:
            passages_cache[pack] = load_passages(pack)
        passages = passages_cache[pack]
        missing = [citation for citation in spec["citations"] if citation not in passages]
        if missing:
            raise SystemExit(f"{spec['id']}: citations not in {pack}: {missing}")

        gate = gate_answer(client, spec["claim"], spec["citations"], passages)
        entry = {
            "id": spec["id"],
            "title": spec["title"],
            "claim": spec["claim"],
            "query": spec.get("query", spec["claim"]),
            "status": STATUS.get(gate["aggregate_badge"], "unresolved"),
            "badge": gate["aggregate_badge"],
            "confidence": {
                "min": gate["min_support"],
                "mean": gate["mean_support"],
            },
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
                result["citation"]
                for result in gate["results"]
                if not result["resolved"]
            ],
            "metrics": {},
            "provenance": (
                f"curated hypothesis, {pack} archive; citations audited by subq-snap-1.3"
            ),
            "pack": pack,
        }
        (OUTPUT / f"{spec['id']}.json").write_text(
            json.dumps(entry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(
            f"{spec['id']}: {gate['aggregate_badge']} "
            f"(min {gate['min_support']:.2f}, mean {gate['mean_support']:.2f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
