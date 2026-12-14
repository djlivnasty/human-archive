#!/usr/bin/env python3
"""Rank candidate authors for an anonymous passage from parallel evidence.

Given [DOC_ID:SECTION], retrieve the most similar passages from the archive,
map each to its author/work from the TEI index, and rank authors by reciprocal
rank. Supports the same English-only mode as find_parallels.

    python scripts/attribute_author.py --citation VC-PHERC1667:col.16 --method dense --english-only
    python scripts/attribute_author.py --citation PER-TLG0059-035-ENG2:973   # sanity: should rank Plato first

The ranking is evidence for a hypothesis, not an attribution.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_benchmarks import BM25, Dense, MODEL_NAMES, load_pack

ROOT = Path(__file__).resolve().parents[1]
AUTHORS = ROOT / "data" / "manifests" / "authors.json"


def english_part(text: str) -> str:
    match = re.search(r"translation:\s*(.+)", text, re.S)
    return match.group(1) if match else text


def rank_authors(
    citation: str,
    pack: str = "3500k",
    method: str = "dense",
    english_only: bool = False,
    model: str = "english",
    include_same_doc: bool = False,
    pool: int = 60,
    top: int = 5,
) -> dict[str, Any]:
    if not AUTHORS.exists():
        raise SystemExit(f"missing {AUTHORS}; run scripts/build_author_index.py")
    index = json.loads(AUTHORS.read_text(encoding="utf-8"))

    records = load_pack(pack)
    target = next(
        (
            record
            for record in records
            if f"{record['doc_id']}:{record['section']}" == citation
        ),
        None,
    )
    if target is None:
        raise SystemExit(f"citation not found in {pack}: {citation}")

    documents = [record["text"] for record in records]
    retriever = (
        BM25(documents)
        if method == "bm25"
        else Dense(documents, pack, MODEL_NAMES[model])
    )
    query = english_part(target["text"]) if english_only else target["text"]
    hits = retriever.top_k(query[:4000], pool * 4)

    scores: dict[str, float] = defaultdict(float)
    examples: dict[str, list[str]] = defaultdict(list)
    considered = 0
    for rank, position in enumerate(hits):
        record = records[position]
        if record["doc_id"] == target["doc_id"] and not include_same_doc:
            continue
        if english_only and record["source"] not in ("perseus_eng", "oracc_eng"):
            continue
        info = index.get(record["doc_id"], {})
        author = info.get("author") or record["doc_id"]
        named = bool(info.get("author"))
        scores[author] += 1.0 / (rank + 1)
        if named and len(examples[author]) < 3:
            examples[author].append(f"{record['doc_id']}:{record['section']}")
        considered += 1
        if considered >= pool:
            break

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:top]
    return {
        "target": citation,
        "pack": pack,
        "method": method,
        "english_only": english_only,
        "model": model,
        "candidates": [
            {
                "author": author,
                "named": bool(examples[author]),
                "score": round(score, 4),
                "examples": examples[author],
            }
            for author, score in ranked
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--citation", required=True, help="DOC_ID:SECTION")
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--method", default="dense", choices=("bm25", "dense"))
    parser.add_argument("--english-only", action="store_true")
    parser.add_argument(
        "--model", default="english", choices=("english", "multilingual")
    )
    parser.add_argument(
        "--include-same-doc",
        action="store_true",
        help="diagnostic: let the target's own document appear",
    )
    parser.add_argument("--pool", type=int, default=60, help="parallel passages to consider")
    parser.add_argument("--authors", type=int, default=5)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    ranking = rank_authors(
        args.citation,
        pack=args.pack,
        method=args.method,
        english_only=args.english_only,
        model=args.model,
        include_same_doc=args.include_same_doc,
        pool=args.pool,
        top=args.authors,
    )
    if args.json:
        print(json.dumps(ranking, indent=2, ensure_ascii=False))
        return 0

    label = args.method + (", english" if args.english_only else "")
    print(f"target: {args.citation} ({label})")
    print(f"{'author':32s} score  examples")
    for candidate in ranking["candidates"]:
        print(
            f"{candidate['author'][:31]:32s} {candidate['score']:5.3f}  "
            f"{', '.join(candidate['examples'])}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
