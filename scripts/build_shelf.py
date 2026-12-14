#!/usr/bin/env python3
"""Build a "shelf": a selected set of whole works that fits the 4M window.

Uses the full-corpus catalogue (scripts/build_catalog.py) to select documents
by author, work substring or language, then packs them deterministically to a
token target.

    python scripts/build_shelf.py --name doxography \
        --authors "Diogenes Laertius,Pseudo-Plutarch,Plutarch" --languages eng --target 3500000
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict, deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_corpus import (
    RAW,
    Section,
    SourceSpec,
    count_tokens,
    dedupe,
    load_tei,
    tei_doc_id,
    unique_loci,
)

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "data" / "manifests" / "catalog.json"
SHELVES = ROOT / "data" / "shelves"
ROOTS = (
    ("perseus-greek", "PER", "CC BY-SA 4.0"),
    ("perseus-latin", "PER", "CC BY-SA 4.0"),
    ("first1k", "F1K", "per text (see DATA_LICENSES.md)"),
)


LANGUAGE_ALIASES = {
    "grc": {"grc", "el", "greek"},
    "lat": {"lat", "la", "latin"},
    "eng": {"eng", "en", "english"},
    "deu": {"deu", "de", "ger"},
    "fre": {"fre", "fr", "fra"},
    "ita": {"ita", "it"},
}


def matches_language(language: str, requested: set[str]) -> bool:
    if not requested:
        return True
    for item in requested:
        if language in LANGUAGE_ALIASES.get(item, {item}):
            return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--authors", default="", help="comma-separated author substrings")
    parser.add_argument("--works", default="", help="comma-separated title substrings")
    parser.add_argument("--languages", default="", help="comma-separated: grc,lat,eng")
    parser.add_argument("--exclude-authors", default="")
    parser.add_argument("--target", type=int, default=3_500_000)
    args = parser.parse_args(argv)

    if not CATALOG.exists():
        raise SystemExit(f"missing {CATALOG}; run scripts/build_catalog.py")
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    authors = [item.strip().lower() for item in args.authors.split(",") if item.strip()]
    works = [item.strip().lower() for item in args.works.split(",") if item.strip()]
    languages = {item.strip().lower() for item in args.languages.split(",") if item.strip()}
    excluded = [item.strip().lower() for item in args.exclude_authors.split(",") if item.strip()]

    def selected(entry: dict) -> bool:
        author = (entry.get("author") or "").lower()
        title = (entry.get("title") or "").lower()
        if authors and not any(item in author for item in authors):
            return False
        if works and not any(item in title for item in works):
            return False
        if languages and not matches_language(entry.get("language") or "", languages):
            return False
        if excluded and any(item in author for item in excluded):
            return False
        return True

    chosen = {doc_id for doc_id, entry in catalog.items() if selected(entry)}
    if not chosen:
        raise SystemExit("no documents matched")

    sections: list[Section] = []
    for root_name, prefix, license in ROOTS:
        root_dir = RAW / root_name
        if not root_dir.exists():
            continue
        spec = SourceSpec("shelf", args.target, license, "tei", (root_name,), lang=None)
        for path in sorted(item for item in root_dir.rglob("*.xml") if item.is_file()):
            if tei_doc_id(path, prefix) not in chosen:
                continue
            sections.extend(load_tei(path, spec, prefix))

    sections = unique_loci(dedupe(sections))
    # Round-robin by author so a large author cannot consume the whole target
    # before a smaller one is reached.
    queues: dict[str, deque] = defaultdict(deque)
    for section in sorted(sections, key=lambda item: (item.doc_id, item.section)):
        author = (catalog.get(section.doc_id) or {}).get("author") or "anonymous"
        queues[author].append(section)
    ordered = []
    while any(queues.values()):
        for author in sorted(queues):
            if queues[author]:
                ordered.append(queues[author].popleft())

    packed, used = [], 0
    for section in ordered:
        tokens = count_tokens(section.render())
        if used + tokens > args.target:
            break
        packed.append((section, tokens))
        used += tokens

    SHELVES.mkdir(parents=True, exist_ok=True)
    path = SHELVES / f"{args.name}.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for section, tokens in packed:
            handle.write(json.dumps(section.as_record(tokens), ensure_ascii=False) + "\n")
    manifest = {
        "shelf": args.name,
        "target_tokens": args.target,
        "tokens_proxy": used,
        "sections": len(packed),
        "documents": len({section.doc_id for section, _ in packed}),
        "selected_documents": len(chosen),
        "languages": sorted(languages),
        "sources": sorted({section.source for section, _ in packed}),
        "licenses": sorted({section.license for section, _ in packed}),
    }
    (SHELVES / f"{args.name}.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(f"wrote {path}: {manifest['documents']}/{len(chosen)} docs, "
          f"{manifest['sections']} sections, {used:,} tokens")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
