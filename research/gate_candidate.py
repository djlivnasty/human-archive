#!/usr/bin/env python3
"""Gate a research claim against archive citations with Snap 1.3.

    python research/gate_candidate.py \
      --claim "..." \
      --citations VC-PHERC1667:col.16,ORA-SAA-10-P334434:tr.5

Prints the aggregate badge plus per-citation support. This is the same audit the
product uses; it lives here so research can run without touching the app.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from citation_gate import gate_answer, load_passages
from subq_client import SubqClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claim", required=True)
    parser.add_argument("--citations", required=True, help="comma-separated DOC:SECTION")
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    citations = [item.strip() for item in args.citations.split(",") if item.strip()]
    passages = load_passages(args.pack)
    missing = [citation for citation in citations if citation not in passages]
    if missing:
        raise SystemExit(f"citations not in {args.pack}: {missing}")

    gate = gate_answer(SubqClient(), args.claim, citations, passages)
    if args.json:
        print(json.dumps(gate, indent=2, ensure_ascii=False))
        return 0
    print(
        f"aggregate: {gate['aggregate_badge']}  "
        f"min {gate['min_support']:.2f}  mean {gate['mean_support']:.2f}  "
        f"resolved {gate['resolved']}/{gate['citations']}"
    )
    for result in gate["results"]:
        print(f"  {result['badge']:5s} {result['citation']:28s} support={result.get('support')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
