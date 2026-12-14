#!/usr/bin/env python3
"""Build a doc_id -> {author, title} index from TEI headers.

Attribution needs human-readable names; the corpus doc ids are neutral by
design. This reads <titleStmt> from the Perseus/First1K files once and caches
the mapping.

    python scripts/build_author_index.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_corpus import RAW, _find, _parse_tei, normalize, tei_doc_id

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "manifests" / "authors.json"
ROOTS = (
    ("perseus-greek", "PER"),
    ("perseus-latin", "PER"),
    ("first1k", "F1K"),
)


def _text(element) -> str:  # noqa: ANN001
    if element is None:
        return ""
    return normalize(" ".join(element.itertext()))


def main() -> int:
    index: dict[str, dict[str, str]] = {}
    for root_name, prefix in ROOTS:
        root_dir = RAW / root_name
        if not root_dir.exists():
            continue
        for path in sorted(item for item in root_dir.rglob("*.xml") if item.is_file()):
            root = _parse_tei(path)
            if root is None:
                continue
            statement = _find(root, "titleStmt")
            if statement is None:
                continue
            doc_id = tei_doc_id(path, prefix)
            author = _text(_find(statement, "author"))
            title = _text(_find(statement, "title"))
            if author or title:
                index[doc_id] = {"author": author, "title": title}
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(
        json.dumps(dict(sorted(index.items())), indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    named = sum(1 for value in index.values() if value["author"])
    print(f"wrote {OUTPUT}: {len(index)} docs, {named} with an author")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
