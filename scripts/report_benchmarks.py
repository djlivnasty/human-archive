#!/usr/bin/env python3
"""Render benchmark result JSONL into a Markdown report.

    python scripts/report_benchmarks.py benchmarks/results/matrix-3500k.jsonl
    python scripts/report_benchmarks.py benchmarks/results/*.jsonl --out REPORT.md
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable


def load(paths: Iterable[Path]) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in paths:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue  # a run may be mid-write
            if not record.get("error"):
                records.append(record)
    return records


def mean(values: Iterable[float]) -> float:
    items = list(values)
    return sum(items) / len(items) if items else 0.0


def _arm(record: dict[str, Any]) -> str:
    retriever = record.get("retriever")
    return f"{record['arm']}/{retriever}" if retriever else record["arm"]


def summarize(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[(_arm(record), record["pack"])].append(record)
    rows = []
    for (arm, pack), items in sorted(groups.items()):
        facts = [r["fact_recall"] for r in items if r.get("fact_recall") is not None]
        rows.append(
            {
                "arm": arm,
                "pack": pack,
                "n": len(items),
                "citation_recall": mean(r.get("citation_recall", 0) for r in items),
                "fact_recall": mean(facts) if facts else None,
                "answer_f1": mean(r.get("answer_f1", 0) for r in items),
                "cached_tokens": mean(r.get("cached_tokens", 0) for r in items),
                "latency_s": mean(r.get("latency_s", 0) for r in items),
            }
        )
    return rows


def render(rows: list[dict[str, Any]], records: list[dict[str, Any]]) -> str:
    lines = [
        "# Lost Library Lab report",
        "",
        "## By arm and pack",
        "",
        "| Arm | Pack | n | Citation recall | Fact recall | Answer F1 | Mean cached | Mean latency |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        fact = "–" if row["fact_recall"] is None else f'{row["fact_recall"]:.3f}'
        lines.append(
            f'| {row["arm"]} | {row["pack"]} | {row["n"]} | '
            f'{row["citation_recall"]:.3f} | {fact} | {row["answer_f1"]:.3f} | '
            f'{row["cached_tokens"]:,.0f} | {row["latency_s"]:.1f}s |'
        )

    lines += [
        "",
        "## By query",
        "",
        "| Query | Arm | Pack | Samples | Citation recall | Fact recall |",
        "|---|---|---|---:|---:|---:|",
    ]
    per_query: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        per_query[(record["query_id"], _arm(record), record["pack"])].append(record)
    for (query, arm, pack), items in sorted(per_query.items()):
        facts = [r["fact_recall"] for r in items if r.get("fact_recall") is not None]
        fact = "–" if not facts else f"{mean(facts):.3f}"
        lines.append(
            f"| {query} | {arm} | {pack} | {len(items)} | "
            f"{mean(r.get('citation_recall', 0) for r in items):.3f} | {fact} |"
        )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    records = load(args.results)
    if not records:
        raise SystemExit("no successful records found")
    report = render(summarize(records), records)
    if args.out:
        args.out.write_text(report, encoding="utf-8")
        print(f"wrote {args.out}")
    else:
        print(report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
