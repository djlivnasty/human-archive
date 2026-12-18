#!/usr/bin/env python3
"""Normalize citation tags in benchmark result files and re-score citation metrics.

The frozen benchmark prompt does not force a model to copy the source prefix.
A long-context run can therefore cite the right passage as
``TLG0004-001-ENG2:8.2.69`` when the archive tag is
``PER-TLG0004-001-ENG2:8.2.69``. That is a formatting miss, not an evidence miss,
and scoring it as recall 0 misreports what the model read.

This script repairs a predicted tag ONLY when exactly one real archive tag is a
plausible match, and reports raw and normalized metrics side by side. It never
touches the recorded answer, the gold citations, or the original JSONL.

    python scripts/normalize_citations.py \
        --pack data/packs/pack-3500k.jsonl \
        --out research/distributed_evidence/results-normalized.jsonl \
        --report research/distributed_evidence/CITATION_NORMALIZATION.md \
        research/distributed_evidence/results-n3.jsonl \
        research/distributed_evidence/results-hybrid-n3.jsonl \
        research/distributed_evidence/results-extension.jsonl \
        research/distributed_evidence/results-extension-hybrid.jsonl
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from typing import Any, Iterable

PREFIXES = ("PER-", "ORA-", "VC-", "F1K-", "SAA-")


def load_valid_tags(pack: Path) -> set[str]:
    tags: set[str] = set()
    with pack.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            tags.add(f"{row['doc_id']}:{row['section']}")
    return tags


def _doc_suffix_index(tags: Iterable[str]) -> dict[str, set[str]]:
    """Map a document-id suffix (without source prefix) to full document ids."""
    index: dict[str, set[str]] = defaultdict(set)
    for tag in tags:
        doc, _ = tag.rsplit(":", 1)
        index[doc].add(doc)
        parts = doc.split("-")
        for cut in range(1, len(parts)):
            index["-".join(parts[cut:])].add(doc)
    return index


def candidates(citation: str, tags: set[str], doc_index: dict[str, set[str]]) -> set[str]:
    if citation in tags:
        return {citation}
    doc, sep, section = citation.rpartition(":")
    if not sep:
        return set()
    found: set[str] = set()
    # 1. Missing or wrong source prefix on an otherwise exact document id.
    for prefix in PREFIXES:
        candidate = f"{prefix}{citation}"
        if candidate in tags:
            found.add(candidate)
    # 2. The document id is a suffix of exactly one real document id.
    for real_doc in doc_index.get(doc, set()):
        candidate = f"{real_doc}:{section}"
        if candidate in tags:
            found.add(candidate)
    return found


def rescore(record: dict[str, Any], tags: set[str], doc_index: dict[str, set[str]]) -> dict[str, Any]:
    gold = set(record.get("gold_citations") or [])
    raw = set(record.get("citations") or [])
    normalized: set[str] = set()
    repaired: list[dict[str, str]] = []
    unresolved: list[str] = []
    for citation in sorted(raw):
        options = candidates(citation, tags, doc_index)
        if len(options) == 1:
            match = next(iter(options))
            normalized.add(match)
            if match != citation:
                repaired.append({"from": citation, "to": match})
        else:
            normalized.add(citation)
            if citation not in tags:
                unresolved.append(citation)

    def metrics(predicted: set[str]) -> dict[str, float]:
        hits = predicted & gold
        precision = len(hits) / len(predicted) if predicted else 0.0
        recall = len(hits) / len(gold) if gold else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        return {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1": round(f1, 4),
        }

    out = dict(record)
    out["citations_normalized"] = sorted(normalized)
    out["citations_repaired"] = repaired
    out["citations_unresolved"] = unresolved
    out["citation_raw"] = metrics(raw)
    out["citation_normalized"] = metrics(normalized)
    return out


def arm_key(record: dict[str, Any]) -> str:
    arm = record.get("arm") or "?"
    retriever = record.get("retriever")
    return f"{arm}/{retriever}" if retriever else arm


def summarize(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[arm_key(row)].append(row)
    summary = []
    for key in sorted(groups):
        group = groups[key]
        summary.append(
            {
                "arm": key,
                "n": len(group),
                "raw_recall": round(sum(r["citation_raw"]["recall"] for r in group) / len(group), 3),
                "normalized_recall": round(
                    sum(r["citation_normalized"]["recall"] for r in group) / len(group), 3
                ),
                "raw_f1": round(sum(r["citation_raw"]["f1"] for r in group) / len(group), 3),
                "normalized_f1": round(
                    sum(r["citation_normalized"]["f1"] for r in group) / len(group), 3
                ),
                "repaired": sum(len(r["citations_repaired"]) for r in group),
                "unresolved": sum(len(r["citations_unresolved"]) for r in group),
            }
        )
    return summary


def markdown(summary: list[dict[str, Any]], per_question: list[dict[str, Any]], files: list[Path]) -> str:
    lines = [
        "# Citation normalization (post hoc)",
        "",
        "The frozen prompt does not force a source prefix. A predicted tag is repaired only when",
        "exactly one real archive tag matches it; otherwise it is left alone and counted as unresolved.",
        "Answer text and gold citations are unchanged.",
        "",
        f"Files: {', '.join(f'`{f.name}`' for f in files)}",
        "",
        "## Aggregate by arm",
        "",
        "| Arm | n | Raw recall | Normalized recall | Raw F1 | Normalized F1 | Repaired | Unresolved |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in summary:
        lines.append(
            f"| {row['arm']} | {row['n']} | {row['raw_recall']:.3f} | "
            f"{row['normalized_recall']:.3f} | {row['raw_f1']:.3f} | "
            f"{row['normalized_f1']:.3f} | {row['repaired']} | {row['unresolved']} |"
        )
    lines += [
        "",
        "## Per question (raw → normalized citation recall)",
        "",
        "| File | Question | Arm | n | Raw | Normalized | Repaired tags |",
        "|---|---|---|---:|---:|---:|---|",
    ]
    for row in per_question:
        repairs = ", ".join(f"`{r['from']}` → `{r['to']}`" for r in row["citations_repaired"])
        lines.append(
            f"| {row['_file']} | {row['query_id']} | {arm_key(row)} | "
            f"{row['_n']} | {row['citation_raw']['recall']:.2f} | "
            f"{row['citation_normalized']['recall']:.2f} | {repairs or '—'} |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args()

    tags = load_valid_tags(args.pack)
    doc_index = _doc_suffix_index(tags)
    rows: list[dict[str, Any]] = []
    for path in args.results:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = rescore(json.loads(line), tags, doc_index)
            record["_file"] = path.name
            rows.append(record)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")

    grouped: dict[tuple[str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["_file"], row["query_id"], arm_key(row))].append(row)
    per_question = []
    for key in sorted(grouped):
        group = grouped[key]
        per_question.append({**group[0], "_n": len(group)})

    args.report.write_text(markdown(summarize(rows), per_question, args.results), encoding="utf-8")
    print(f"wrote {args.out} ({len(rows)} records)")
    print(f"wrote {args.report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
