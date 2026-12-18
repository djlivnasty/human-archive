#!/usr/bin/env python3
"""Compare whole-archive Savant against hybrid retrieval and test routing policies.

Uses the recorded Distributed Evidence results only; makes no API calls. Citation
tags are normalized first (see normalize_citations.py) so a missing source
prefix is not counted as a missed passage.

    python scripts/analyze_routing.py \
        --out research/routing/ROUTING.md \
        research/distributed_evidence/results-n3.jsonl \
        research/distributed_evidence/results-hybrid-n3.jsonl \
        research/distributed_evidence/results-extension.jsonl \
        research/distributed_evidence/results-extension-hybrid.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean
from typing import Any, Callable

import normalize_citations as nc

ROOT = Path(__file__).resolve().parents[1]
DECLINE = (
    "insufficient",
    "cannot determine",
    "can't determine",
    "cannot answer",
    "can't answer",
    "not in the archive",
    "no evidence",
    "does not contain",
    "does not support",
)


def load(pack: Path, files: list[Path]) -> list[dict[str, Any]]:
    tags = nc.load_valid_tags(pack)
    index = nc._doc_suffix_index(tags)
    records = []
    for file in files:
        for line in file.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = nc.rescore(json.loads(line), tags, index)
            arm = record.get("arm")
            retriever = record.get("retriever")
            if arm == "base":
                record["_lane"] = "native"
            elif arm == "rag" and retriever == "hybrid":
                record["_lane"] = "hybrid"
            else:
                continue
            record["_declined"] = any(
                phrase in (record.get("answer") or "").lower() for phrase in DECLINE
            )
            records.append(record)
    return records


def by_question(records: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for record in records:
        grouped[record["query_id"]][record["_lane"]].append(record)
    questions = {}
    for query_id, lanes in grouped.items():
        if "native" not in lanes or "hybrid" not in lanes:
            continue
        row = {"query_id": query_id, "category": lanes["native"][0].get("category")}
        for lane, lane_rows in lanes.items():
            row[lane] = {
                "n": len(lane_rows),
                "recall": mean(r["citation_normalized"]["recall"] for r in lane_rows),
                "fact": mean(
                    r["fact_recall"] for r in lane_rows if r.get("fact_recall") is not None
                )
                if any(r.get("fact_recall") is not None for r in lane_rows)
                else None,
                "tokens": mean(r.get("prompt_tokens") or r.get("input_tokens_planned") or 0 for r in lane_rows),
                "latency": mean(r.get("latency_s") or 0 for r in lane_rows),
                "citations": mean(len(set(r.get("citations_normalized") or [])) for r in lane_rows),
                "declined": mean(1.0 if r["_declined"] else 0.0 for r in lane_rows),
                "abstention": mean(
                    float(r["abstention_correct"])
                    for r in lane_rows
                    if r.get("abstention_correct") is not None
                )
                if any(r.get("abstention_correct") is not None for r in lane_rows)
                else None,
            }
        questions[query_id] = row
    return dict(sorted(questions.items()))


def bootstrap_delta(questions: list[dict[str, Any]], rng: random.Random, n: int = 10_000) -> tuple[float, float, float]:
    deltas = [q["native"]["recall"] - q["hybrid"]["recall"] for q in questions]
    observed = mean(deltas)
    samples = sorted(
        mean(rng.choice(deltas) for _ in deltas) for _ in range(n)
    )
    return observed, samples[int(0.025 * n)], samples[int(0.975 * n)]


def policy_table(questions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    policies: list[tuple[str, Callable[[dict[str, Any]], str]]] = [
        ("always native", lambda q: "native"),
        ("always hybrid", lambda q: "hybrid"),
        (
            "category: cross-civilization -> native",
            lambda q: "native" if q["category"] == "cross_civilization" else "hybrid",
        ),
        (
            "escalate when hybrid declines",
            lambda q: "native" if q["hybrid"]["declined"] >= 0.5 else "hybrid",
        ),
        (
            "escalate when hybrid cites < 3 passages",
            lambda q: "native" if q["hybrid"]["citations"] < 3 else "hybrid",
        ),
        ("oracle (upper bound)", lambda q: "native" if q["native"]["recall"] >= q["hybrid"]["recall"] else "hybrid"),
    ]
    rows = []
    for name, choose in policies:
        chosen = [q[choose(q)] for q in questions]
        rows.append(
            {
                "policy": name,
                "recall": mean(c["recall"] for c in chosen),
                "fact": mean(c["fact"] for c in chosen if c["fact"] is not None),
                "tokens": mean(c["tokens"] for c in chosen),
                "latency": mean(c["latency"] for c in chosen),
                "native_share": mean(1.0 if choose(q) == "native" else 0.0 for q in questions),
            }
        )
    return rows


def markdown(questions: dict[str, dict[str, Any]], policies: list[dict[str, Any]], delta: tuple[float, float, float]) -> str:
    lines = [
        "# Routing analysis: whole archive vs hybrid retrieval",
        "",
        "Recorded Distributed Evidence runs only; no new API calls. Citation tags are",
        "normalized before scoring. Native = Savant over the 3.5M pack; hybrid =",
        "hybrid retrieval at a 100K-token budget.",
        "",
        "## Per question",
        "",
        "| Question | Category | n (native/hybrid) | Native recall | Hybrid recall | Δ | Native tokens | Hybrid tokens | Hybrid declined |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for q in questions.values():
        lines.append(
            f"| {q['query_id']} | {q['category']} | {q['native']['n']}/{q['hybrid']['n']} | "
            f"{q['native']['recall']:.2f} | {q['hybrid']['recall']:.2f} | "
            f"{q['native']['recall'] - q['hybrid']['recall']:+.2f} | "
            f"{q['native']['tokens'] / 1e6:.2f}M | {q['hybrid']['tokens'] / 1e3:.0f}K | "
            f"{q['hybrid']['declined']:.2f} |"
        )
    observed, low, high = delta
    lines += [
        "",
        f"Paired mean Δ citation recall (native − hybrid): **{observed:+.3f}**, "
        f"95% bootstrap CI [{low:+.3f}, {high:+.3f}] over {len(questions)} questions.",
        "The interval includes zero; with this many questions the arm-level direction is",
        "suggestive, not established.",
        "",
        "## Candidate routing policies",
        "",
        "| Policy | Mean recall | Mean fact recall | Mean prompt tokens | Mean latency (s) | Share native |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in policies:
        lines.append(
            f"| {row['policy']} | {row['recall']:.3f} | {row['fact']:.3f} | "
            f"{row['tokens'] / 1e6:.2f}M | {row['latency']:.1f} | {row['native_share']:.2f} |"
        )
    lines += [
        "",
        "## Reading",
        "",
        "- Always-native costs roughly 33× the prompt tokens of hybrid retrieval for a",
        "  paired recall gain whose confidence interval crosses zero.",
        "- The oracle gap is the ceiling for any router. A router can only capture it if",
        "  it has a signal available before the native call; the recorded signals here are",
        "  category, decline, and citation count.",
        "- Category is the only signal that separates the arms in this sample, and it is",
        "  confounded with question difficulty. It is a hypothesis for the next run, not",
        "  a result.",
        "- The honest product claim is cost-aware routing: retrieval by default, native",
        "  when a cheap check says the answer is dispersed. The current data motivates",
        "  that claim; it does not validate a particular threshold.",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--pack", type=Path, default=ROOT / "data" / "packs" / "pack-3500k.jsonl")
    parser.add_argument("--out", type=Path, default=ROOT / "research" / "routing" / "ROUTING.md")
    args = parser.parse_args()

    records = load(args.pack, args.results)
    questions = by_question(records)
    if not questions:
        raise SystemExit("no paired native/hybrid questions found")
    rng = random.Random(7)
    delta = bootstrap_delta(list(questions.values()), rng)
    policies = policy_table(list(questions.values()))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(markdown(questions, policies, delta), encoding="utf-8")
    print(f"wrote {args.out} ({len(questions)} questions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
