#!/usr/bin/env python3
"""Build the hypothesis ledger from the gated flagship investigations.

A hypothesis is not recovered text. Each entry records:
  claim       a proposition, not a translation
  status      supported / contested / unresolved, from the Snap aggregate
  confidence  min and mean citation support
  citations   every [DOC:SECTION] with its badge and passage preview
  unresolved  citations the archive could not resolve (hallucination signal)

    python scripts/build_ledger.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAGSHIP = ROOT / "web" / "data" / "flagship"
OUTPUT = ROOT / "web" / "data" / "hypotheses.json"

STATUS = {"green": "supported", "amber": "contested", "red": "unresolved"}


def main() -> int:
    passages: dict[str, str] = {}
    passages_path = FLAGSHIP / "passages.json"
    if passages_path.exists():
        passages = json.loads(passages_path.read_text(encoding="utf-8"))

    hypotheses = []
    curated_dir = ROOT / "web" / "data" / "hypotheses"
    if curated_dir.exists():
        for path in sorted(curated_dir.glob("*.json")):
            hypotheses.append(json.loads(path.read_text(encoding="utf-8")))
    for path in sorted(FLAGSHIP.glob("q-*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        gate = data["gate"]
        results = gate["results"]
        supports = [
            result["support"]
            for result in results
            if result.get("resolved") and result.get("support") is not None
        ]
        hypotheses.append(
            {
                "id": data["id"],
                "title": data["title"],
                "claim": data["title"],
                "query": data["query"],
                "status": STATUS.get(gate["aggregate_badge"], "unresolved"),
                "badge": gate["aggregate_badge"],
                "confidence": {
                    "min": round(min(supports), 4) if supports else 0.0,
                    "mean": round(sum(supports) / len(supports), 4) if supports else 0.0,
                },
                "citations": [
                    {
                        "citation": result["citation"],
                        "resolved": result["resolved"],
                        "badge": result["badge"],
                        "support": result.get("support"),
                        "passage": passages.get(result["citation"]),
                    }
                    for result in results
                ],
                "unresolved": [
                    result["citation"] for result in results if not result["resolved"]
                ],
                "metrics": data.get("metrics", {}),
                "provenance": data.get("provenance", ""),
            }
        )

    counts: dict[str, int] = {}
    for hypothesis in hypotheses:
        counts[hypothesis["status"]] = counts.get(hypothesis["status"], 0) + 1

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(
            {
                "generated_from": "web/data/flagship",
                "note": (
                    "Hypotheses are evidence-audited interpretations, not recovered "
                    "text. Status comes from the Snap aggregate badge; confidence "
                    "from per-citation support."
                ),
                "counts": counts,
                "hypotheses": hypotheses,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"wrote {OUTPUT}: {len(hypotheses)} hypotheses {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
