#!/usr/bin/env python3
"""Find parallel passages for one archive section.

Given [DOC_ID:SECTION], search the whole pack for the passages that most
resemble it (lexically or semantically), excluding its own document. This is
the discovery primitive behind authorship parallels and cross-civilization
correlation.

    python scripts/find_parallels.py --citation VC-PHERC1667:col.16 --top 8
    python scripts/find_parallels.py --citation VC-PHERC1667:col.16 --method dense

Dense uses bge-small-en-v1.5 with cached document embeddings; the first run on
a new pack spends a few minutes embedding it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from run_benchmarks import BM25, Dense, MODEL_NAMES, load_pack


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--citation", required=True, help="DOC_ID:SECTION")
    parser.add_argument("--pack", default="3500k")
    parser.add_argument("--method", default="bm25", choices=("bm25", "dense"))
    parser.add_argument(
        "--model", default="english", choices=("english", "multilingual")
    )
    parser.add_argument("--top", type=int, default=8)
    parser.add_argument(
        "--english-only",
        action="store_true",
        help="query with the English translation and keep English-bearing sources",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    records = load_pack(args.pack)
    target = next(
        (
            record
            for record in records
            if f"{record['doc_id']}:{record['section']}" == args.citation
        ),
        None,
    )
    if target is None:
        raise SystemExit(f"citation not found in {args.pack}: {args.citation}")

    documents = [record["text"] for record in records]
    retriever = (
        BM25(documents)
        if args.method == "bm25"
        else Dense(documents, args.pack, MODEL_NAMES[args.model])
    )
    query_text = target["text"]
    if args.english_only:
        match = re.search(r"translation:\s*(.+)", query_text, re.S)
        if match:
            query_text = match.group(1)
    hits = retriever.top_k(query_text[:4000], args.top * 8)

    parallels = []
    for index in hits:
        record = records[index]
        if record["doc_id"] == target["doc_id"]:
            continue
        if args.english_only and record["source"] not in ("perseus_eng", "oracc_eng"):
            continue
        parallels.append(
            {
                "citation": f"{record['doc_id']}:{record['section']}",
                "source": record["source"],
                "text": record["text"][:400],
            }
        )
        if len(parallels) >= args.top:
            break

    if args.json:
        print(json.dumps(
            {"target": args.citation, "method": args.method, "parallels": parallels},
            indent=2,
            ensure_ascii=False,
        ))
        return 0

    print(f"target: {args.citation} ({args.method})")
    for parallel in parallels:
        print(f"\n{parallel['citation']}  [{parallel['source']}]")
        print("  " + parallel["text"].replace("\n", " "))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
