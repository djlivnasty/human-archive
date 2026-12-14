#!/usr/bin/env python3
"""Export a gated flagship investigation from a benchmark result file.

Picks the best base-arm sample for a query (citation recall, then fact recall,
then latency), audits its citations with Snap 1.3, and writes the static JSON
the workbench renders.

    python scripts/export_flagship.py \
        --result benchmarks/results/matrix-3500k-r3.jsonl \
        --query Q-0005 \
        --title "Eclipse in Adar: the substitute-king ritual" \
        --out web/data/flagship/q-0005.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from citation_gate import gate_answer, load_passages
from subq_client import SubqClient

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "benchmarks" / "queries"


def load_query(query_id: str) -> dict:
    for path in sorted(QUERIES.glob("*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            query = json.loads(line)
            if query["id"] == query_id:
                return query
    raise SystemExit(f"query {query_id} not found in {QUERIES}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--title", default=None)
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    query = load_query(args.query)
    records = [
        json.loads(line)
        for line in args.result.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    candidates = [
        record
        for record in records
        if record.get("query_id") == args.query
        and record.get("arm") == "base"
        and record.get("pack") == args.pack
        and not record.get("error")
    ]
    if not candidates:
        raise SystemExit(f"no successful base-arm records for {args.query} at {args.pack}")

    best = max(
        candidates,
        key=lambda record: (
            record["citation_recall"],
            record.get("fact_recall") or 0,
            -record["latency_s"],
        ),
    )
    gate = gate_answer(
        SubqClient(), best["answer"], best["citations"], load_passages(args.pack)
    )
    flagship = {
        "id": query["id"],
        "title": args.title or query["id"],
        "pack": best["pack"],
        "query": query["query"],
        "answer": best["answer"],
        "citations": best["citations"],
        "gate": {
            "aggregate_badge": gate["aggregate_badge"],
            "min_support": gate["min_support"],
            "mean_support": gate["mean_support"],
            "results": [
                {
                    key: result.get(key)
                    for key in ("citation", "badge", "support", "normalized_score", "resolved")
                }
                for result in gate["results"]
            ],
        },
        "metrics": {
            "citation_recall": best["citation_recall"],
            "citation_precision": best["citation_precision"],
            "fact_recall": best.get("fact_recall"),
            "answer_f1": best["answer_f1"],
            "latency_s": best["latency_s"],
            "prompt_tokens": best["prompt_tokens"],
            "cached_tokens": best["cached_tokens"],
        },
        "provenance": (
            f"subq-savant-1.4, base arm, {best['pack']} pack; "
            "citations audited by subq-snap-1.3"
        ),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(flagship, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {args.out}: gate {gate['aggregate_badge']}, "
        f"min support {gate['min_support']:.2f}, "
        f"{gate['resolved']}/{gate['citations']} citations resolved",
        file=sys.stderr,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
