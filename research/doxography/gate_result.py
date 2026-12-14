#!/usr/bin/env python3
"""Gate the citations of a saved collation result.

Reads result.json, keeps up to --limit unique citations that resolve in the
shelf, asks Snap whether each cited passage supports its sentence, and writes
result-gated.json. The aggregate badge and per-citation support are the same
audit the product uses.

    python research/doxography/gate_result.py --limit 15
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from citation_gate import aggregate_badge, claim_for, gate_citation, load_passages
from subq_client import SubqClient

HERE = Path(__file__).resolve().parent
INPUT = HERE / "result.json"
OUTPUT = HERE / "result-gated.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=15)
    parser.add_argument("--shelf", default="doxography")
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)

    data = json.loads(args.input.read_text(encoding="utf-8"))
    passages = load_passages(args.shelf)
    client = SubqClient()

    results = []
    for citation in dict.fromkeys(data.get("citations") or []):
        if len(results) >= args.limit:
            break
        passage = passages.get(citation)
        if passage is None:
            results.append({"citation": citation, "resolved": False, "badge": "red"})
            continue
        results.append(
            gate_citation(client, claim_for(data["answer"], citation), citation, passage)
        )

    aggregate = aggregate_badge(results)
    payload = {**data, "gate": {"aggregate": aggregate, "results": results}}
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"gate: {aggregate} over {len(results)} citations -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
