#!/usr/bin/env python3
"""Catalogue every Greek/Latin TEI document on disk.

The 3.5M benchmark pack is a sample. The full Perseus + First1K corpora are
much larger, so a general research tool needs a catalogue to select a shelf
(all of Plato, all of Plutarch, one genre, one century) before packing it into
the 4M window.

Entry: doc_id -> author, title, language, sections, chars, approx_tokens.

    python scripts/build_catalog.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_corpus import RAW, _collect_text, _find, _local, _parse_tei, tei_doc_id

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "manifests" / "catalog.json"
ROOTS = (
    ("perseus-greek", "PER"),
    ("perseus-latin", "PER"),
    ("first1k", "F1K"),
)


def leaf_divs(elem) -> int:  # noqa: ANN001
    total = 0
    stack = [elem]
    while stack:
        node = stack.pop()
        children = [child for child in node if _local(child.tag) == "div"]
        if children:
            stack.extend(children)
        else:
            total += 1
    return total


def language_of(path: Path, root) -> str:  # noqa: ANN001
    name = path.name.lower()
    if "grc" in name:
        return "grc"
    if "lat" in name:
        return "lat"
    if "eng" in name:
        return "eng"
    lang_usage = _find(root, "langUsage")
    if lang_usage is not None:
        for node in lang_usage.iter():
            ident = node.get("ident")
            if ident:
                return ident
    text_node = _find(root, "text")
    if text_node is not None:
        xml_lang = text_node.get("{http://www.w3.org/XML/1998/namespace}lang")
        if xml_lang:
            return xml_lang.split("-")[0]
    return "?"


def main() -> int:
    catalog: dict[str, dict] = {}
    for root_name, prefix in ROOTS:
        root_dir = RAW / root_name
        if not root_dir.exists():
            continue
        for path in sorted(item for item in root_dir.rglob("*.xml") if item.is_file()):
            root = _parse_tei(path)
            if root is None:
                continue
            body = _find(root, "body")
            if body is None:
                continue
            text = _collect_text(body)
            if not text:
                continue
            doc_id = tei_doc_id(path, prefix)
            statement = _find(root, "titleStmt")
            author = " ".join(_find(statement, "author").itertext()).strip() if statement is not None and _find(statement, "author") is not None else ""
            title = " ".join(_find(statement, "title").itertext()).strip() if statement is not None and _find(statement, "title") is not None else ""
            entry = catalog.setdefault(
                doc_id,
                {
                    "author": author,
                    "title": title,
                    "language": language_of(path, root),
                    "sections": 0,
                    "chars": 0,
                },
            )
            entry["sections"] += leaf_divs(body)
            entry["chars"] += len(text)
            if author and not entry["author"]:
                entry["author"] = author

    for entry in catalog.values():
        entry["approx_tokens"] = int(entry["chars"] / 3.5)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(dict(sorted(catalog.items())), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    by_language: Counter[str] = Counter()
    by_author: Counter[str] = Counter()
    for entry in catalog.values():
        by_language[entry["language"]] += entry["approx_tokens"]
        by_author[entry["author"] or "(unknown)"] += entry["approx_tokens"]
    total = sum(by_language.values())
    print(f"wrote {OUTPUT}: {len(catalog)} documents, ~{total:,} approx tokens")
    print("by language:", dict(by_language))
    print("top authors:", by_author.most_common(12))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
