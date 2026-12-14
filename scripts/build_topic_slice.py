#!/usr/bin/env python3
"""Build a curated topic slice for the live workbench.

The benchmark packs are uniform samples; a live "ask the archive" slice should
guarantee the flagship documents are present. This selects whole documents from
the 3.5M archive by a weighted keyword profile, always includes the Vesuvius
edition, and fills to a token target.

    python scripts/build_topic_slice.py
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PACKS = ROOT / "data" / "packs"
TOPICS = ROOT / "data" / "topics"
STAGING = ROOT / "data" / "staging"

# Herculaneum papyri + Hellenistic/Stoic philosophy, weighted.
KEYWORDS: dict[str, int] = {
    "herculaneum": 8,
    "papyrus": 3,
    "chrysippus": 8,
    "stoic": 6,
    "zeno": 5,
    "cleanthes": 5,
    "epictetus": 6,
    "marcus aurelius": 6,
    "seneca": 5,
    "diogenes laertius": 4,
    "phronesis": 4,
    "practical wisdom": 3,
    "virtue": 2,
    "providence": 3,
    "fate": 2,
    "passion": 2,
    "philosoph": 1,
}


def _doc_key(doc_id: str) -> str:
    return hashlib.sha256(doc_id.encode()).hexdigest()


def _score(text: str) -> int:
    lowered = text.lower()
    return sum(
        weight * min(lowered.count(word), 5) for word, weight in KEYWORDS.items()
    )


def extra_records() -> list[dict[str, Any]]:
    """Curated texts appended directly to the topic (never to the benchmark pack).

    Keeps the benchmark corpus frozen while the workbench product gains
    material such as the PHerc. Paris 4 excerpts.
    """
    from build_corpus import SourceSpec, count_tokens, load_vesuvius

    spec = SourceSpec(
        "vesuvius", 15_000, "Vesuvius Challenge (see DATA_LICENSES.md)", "text", ("vesuvius",)
    )
    records: list[dict[str, Any]] = []
    if not STAGING.exists():
        return records
    for path in sorted(STAGING.glob("*.txt")):
        for section in load_vesuvius(path, spec):
            records.append(
                {
                    "doc_id": section.doc_id,
                    "section": section.section,
                    "text": section.text,
                    "source": section.source,
                    "license": section.license,
                    "tokens": count_tokens(section.render()),
                }
            )
    return records


def build(pack: str, target: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    records = [
        json.loads(line)
        for line in (PACKS / f"pack-{pack}.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_doc: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for record in records:
        by_doc[record["doc_id"]].append(record)

    ranked = []
    for doc_id, items in by_doc.items():
        items.sort(key=lambda item: item["section"])
        tokens = sum(int(item.get("tokens", 0)) for item in items)
        text = " ".join(item["text"] for item in items)
        ranked.append((_score(text), tokens, _doc_key(doc_id), doc_id, items))
    ranked.sort(key=lambda row: (-row[0], row[2]))

    selected = []
    used = 0
    # The Vesuvius edition is mandatory: the slice exists for these questions.
    for row in ranked:
        if row[4][0]["source"] == "vesuvius":
            selected.append(row)
            used += row[1]
    for row in ranked:
        if row[4][0]["source"] == "vesuvius" or row[0] <= 0:
            continue
        if used + row[1] > target:
            continue
        selected.append(row)
        used += row[1]
    selected.sort(key=lambda row: (-row[0], row[2]))

    output = [record for row in selected for record in row[4]]
    extras = extra_records()
    output.extend(extras)
    used += sum(int(record["tokens"]) for record in extras)
    manifest = {
        "topic": "herculaneum",
        "pack": pack,
        "target_tokens": target,
        "tokens_proxy": used,
        "sections": len(output),
        "documents": len(selected),
        "extras": sorted({record["doc_id"] for record in extras}),
        "sources": sorted({record["source"] for record in output}),
        "keywords": KEYWORDS,
        "top_documents": [
            {"doc_id": row[3], "score": row[0], "tokens": row[1]} for row in selected[:20]
        ],
    }
    return output, manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--target", type=int, default=1_500_000)
    args = parser.parse_args(argv)

    records, manifest = build(args.pack, args.target)
    TOPICS.mkdir(parents=True, exist_ok=True)
    path = TOPICS / "herculaneum.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    (TOPICS / "herculaneum.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(
        f"wrote {path}: {manifest['documents']} documents, "
        f"{manifest['sections']} sections, {manifest['tokens_proxy']:,} tokens"
    )
    for row in manifest["top_documents"][:8]:
        print(f"  {row['score']:5d} {row['tokens']:7d} {row['doc_id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
