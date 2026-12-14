#!/usr/bin/env python3
"""Plato source inventory over the actual r4 archive.

Reports what the 3.5M pack really contains: Platonic works by edition and
language, other authors quoting or discussing Plato, and term-level evidence
for the unwritten doctrines, reality, soul/dreams and critic investigations.

    python research/plato/inventory.py
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "data" / "packs" / "pack-3500k.jsonl"
AUTHORS = ROOT / "data" / "manifests" / "authors.json"
OUT = Path(__file__).resolve().parent / "INVENTORY.md"

PLATO_TLG = "TLG0059"
KEY_WORKS = (
    "Meno", "Phaedo", "Phaedrus", "Republic", "Theaetetus", "Timaeus",
    "Gorgias", "Symposium", "Laws", "Parmenides", "Sophist", "Statesman",
    "Critias", "Apology", "Crito", "Epistles", "Letters", "Epinomis",
    "Definitions", "Axiochus",
)
TERMS = {
    "unwritten teachings": ("unwritten", "agrafa", "ἄγραφ"),
    "On the Good": ("on the good", "περὶ τἀγαθοῦ", "peri tagathou"),
    "One and indefinite dyad": ("indefinite dyad", "ἀόριστος δυάς", "dyad"),
    "Seventh Letter": ("seventh letter", "letter vii", "ἑβδόμη"),
    "dreams": ("dream",),
    "recollection": ("recollection", "recollect", "ἀνάμνη"),
    "myth of Er": ("myth of er", "armenius", "ἠρὸς"),
    "immortality": ("immortal",),
}


def main() -> int:
    records = [json.loads(line) for line in PACK.open(encoding="utf-8")]
    index = json.loads(AUTHORS.read_text(encoding="utf-8"))

    def meta(doc_id: str) -> dict:
        return index.get(doc_id) or {}

    plato_docs: dict[str, dict] = defaultdict(
        lambda: {"sections": 0, "tokens": 0, "license": ""}
    )
    for record in records:
        if PLATO_TLG in record["doc_id"]:
            entry = plato_docs[record["doc_id"]]
            entry["sections"] += 1
            entry["tokens"] += int(record.get("tokens", 0))
            entry["license"] = record.get("license", "")

    titles = {
        doc: (meta(doc).get("title") or "")
        for doc in plato_docs
    }
    lang = lambda doc: "Greek" if "GRC" in doc else "English" if "ENG" in doc else "?"
    editions = Counter(
        (titles[doc], lang(doc)) for doc in plato_docs
    )

    mentions: Counter[str] = Counter()
    for record in records:
        if PLATO_TLG in record["doc_id"]:
            continue
        low = record["text"].lower()
        count = low.count("plato") + low.count("πλάτων")
        if count:
            mentions[record["doc_id"]] += count

    by_author: Counter[str] = Counter()
    for doc, count in mentions.items():
        by_author[meta(doc).get("author") or doc] += count

    lines = [
        "# Plato source inventory (r4 archive)",
        "",
        f"Corpus: {len(records)} sections, 3.5M proxy tokens.",
        "",
        "## Platonic works present",
        "",
        "| Document | Title | Language | Sections | Tokens | License |",
        "|---|---|---|---:|---:|---|",
    ]
    for doc in sorted(plato_docs, key=lambda d: (titles[d], lang(d))):
        entry = plato_docs[doc]
        lines.append(
            f"| {doc} | {titles[doc] or '?'} | {lang(doc)} | {entry['sections']} | "
            f"{entry['tokens']:,} | {entry['license']} |"
        )

    lines += ["", "## Key works: present or absent", ""]
    for work in KEY_WORKS:
        found = sorted(
            doc for doc in plato_docs if work.lower() in titles[doc].lower()
        )
        status = ", ".join(f"{doc} ({lang(doc)})" for doc in found) if found else "**absent**"
        lines.append(f"- {work}: {status}")

    lines += [
        "",
        "## Other authors quoting or discussing Plato",
        "",
        "| Author | Mentions |",
        "|---|---:|",
    ]
    for author, count in by_author.most_common(20):
        lines.append(f"| {author} | {count} |")

    lines += ["", "Document detail:", ""]
    for doc, count in mentions.most_common(25):
        info = meta(doc)
        lines.append(
            f"- {doc} ({info.get('author') or '?'}, {info.get('title') or '?'}): {count}"
        )

    for label, terms in TERMS.items():
        hits = []
        for record in records:
            low = record["text"].lower()
            if any(term in low for term in terms):
                hits.append(record)
        authors = Counter(
            meta(record["doc_id"]).get("author") or record["doc_id"] for record in hits
        )
        lines += ["", f"## Term search: {label}", "", f"{len(hits)} sections. Top sources:"]
        for author, count in authors.most_common(6):
            lines.append(f"- {author}: {count}")
        for record in hits[:5]:
            lines.append(
                f"  - {record['doc_id']}:{record['section']} - "
                + record["text"][:150].replace("\n", " ")
            )

    lines += [
        "",
        "## Limits",
        "",
        "- Dates are not in the corpus; standard chronology must be added by hand.",
        "- The archive is a 3.5M-token sample, not the complete Platonic corpus or",
        "  the complete ancient testimony about Plato.",
        "- Authenticity, completeness and source dependence cannot be read off",
        "  the text; they need the editors' and scholars' apparatus.",
    ]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")
    print("Plato documents:", len(plato_docs), "| editions by work/language:", len(editions))
    print("Quoting/discussing authors:", by_author.most_common(8))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
