#!/usr/bin/env python3
"""Precision audits for saved answers: ALCE-style citation quality and
FActScore-style atomic fact precision.

Citation quality works per statement: every sentence with citations is checked
against each cited passage with Snap. A statement is supported if any citation
supports it (recall); citation precision is the share of its citations that are
load-bearing.

Atomic fact precision decomposes the answer into atomic facts with Savant, then
verifies each fact against the answer's cited evidence with Snap.

    python scripts/citation_quality.py --result research/distributed_evidence/results.jsonl --query DE-05

Read-only: it never rewrites the results file.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from citation_gate import QUESTIONS as GATE_QUESTIONS, load_passages
from run_benchmarks import extract_citations, load_pack
from subq_client import SubqClient, build_messages, message_text

SENTENCE = re.compile(r"(?<=[.!?])\s+")


def snap_support(client: SubqClient, claim: str, passage: str) -> float:
    response = client.systemone(
        state={"claim": claim, "citation": passage},
        questions=GATE_QUESTIONS,
    )
    return float(response["answers"]["supported"]["noul"])


def citation_quality(
    client: SubqClient, answer: str, passages: dict[str, str]
) -> dict:
    statements = [part for part in SENTENCE.split(answer.strip()) if extract_citations(part)]
    rows = []
    for statement in statements:
        citations = extract_citations(statement)
        resolved = [citation for citation in citations if citation in passages]
        unresolved = [citation for citation in citations if citation not in passages]
        supports = [
            snap_support(client, statement, f"[{citation}] {passages[citation]}")
            for citation in resolved
        ]
        rows.append(
            {
                "statement": statement[:220],
                "citations": citations,
                "unresolved": unresolved,
                "support_max": round(max(supports), 4) if supports else 0.0,
                "citation_precision": round(
                    sum(1 for value in supports if value >= 0.5) / len(supports), 4
                )
                if supports
                else 0.0,
            }
        )
    recall = (
        sum(1 for row in rows if row["support_max"] >= 0.5) / len(rows) if rows else 0.0
    )
    precision = (
        sum(row["citation_precision"] for row in rows) / len(rows) if rows else 0.0
    )
    return {
        "statements": len(rows),
        "statement_citation_recall": round(recall, 4),
        "statement_citation_precision": round(precision, 4),
        "unresolved_tags": sum(len(row["unresolved"]) for row in rows),
        "rows": rows,
    }


def atomic_fact_precision(
    client: SubqClient, answer: str, passages: dict[str, str], limit: int = 20
) -> dict:
    citations = [c for c in extract_citations(answer) if c in passages]
    evidence = "\n\n".join(f"[{c}] {passages[c][:1800]}" for c in citations)
    if not evidence:
        return {"facts": 0, "supported": 0, "atomic_fact_precision": None}
    messages = build_messages(
        "You extract atomic facts. Return one short, self-contained fact per line, "
        "no numbering and no commentary. Only facts asserted in the answer.",
        evidence,
        f"List the atomic facts asserted in this answer:\n\n{answer}",
    )
    response = client.chat(
        messages, reasoning_effort="low", max_tokens=16_000
    )
    facts = [
        line.strip(" -•\t")
        for line in (message_text(response) or "").splitlines()
        if line.strip()
    ][:limit]
    supported = 0
    checked = []
    for fact in facts:
        value = snap_support(client, fact, evidence)
        checked.append({"fact": fact, "support": round(value, 4)})
        if value >= 0.5:
            supported += 1
    return {
        "facts": len(facts),
        "supported": supported,
        "atomic_fact_precision": round(supported / len(facts), 4) if facts else None,
        "checked": checked,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--query", default=None)
    parser.add_argument("--limit", type=int, default=1)
    parser.add_argument("--pack-arm", default="base")
    parser.add_argument("--skip-facts", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    passages = load_passages(args.pack)
    records = [
        json.loads(line)
        for line in args.result.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    picked = [
        record
        for record in records
        if not record.get("error")
        and record.get("arm") == args.pack_arm
        and record.get("pack") == args.pack
        and (args.query is None or record.get("query_id") == args.query)
    ][: args.limit]
    if not picked:
        raise SystemExit("no matching records")

    client = SubqClient()
    output = []
    for record in picked:
        quality = citation_quality(client, record["answer"], passages)
        facts = (
            {"skipped": True}
            if args.skip_facts
            else atomic_fact_precision(client, record["answer"], passages)
        )
        entry = {"query_id": record["query_id"], "citation_quality": quality, "fact_precision": facts}
        output.append(entry)
        print(
            f"{record['query_id']}: statements={quality['statements']} "
            f"cit_recall={quality['statement_citation_recall']} "
            f"cit_precision={quality['statement_citation_precision']} "
            f"unresolved={quality['unresolved_tags']} "
            f"fact_precision={facts.get('atomic_fact_precision')}"
        )

    if args.out:
        args.out.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
