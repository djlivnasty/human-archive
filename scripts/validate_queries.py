#!/usr/bin/env python3
"""Validate that every gold citation exists in the given packs.

    python scripts/validate_queries.py benchmarks/queries/*.jsonl
    python scripts/validate_queries.py benchmarks/queries/ladder.jsonl --packs 100k,500k,1500k,3500k

Exits non-zero if any citation is missing.
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("queries", nargs="+", type=Path)
    parser.add_argument("--packs", default="100k,500k,1500k,3500k")
    parser.add_argument(
        "--check-facts",
        action="store_true",
        help="check that each gold fact's words occur in its cited passages",
    )
    args = parser.parse_args(argv)

    packs = [pack.strip() for pack in args.packs.split(",") if pack.strip()]
    available: dict[str, set[str]] = {}
    for pack in packs:
        path = ROOT / "data" / "packs" / f"pack-{pack}.jsonl"
        if not path.exists():
            raise SystemExit(f"missing {path}; run scripts/build_corpus.py pack")
        available[pack] = {
            f"{record['doc_id']}:{record['section']}"
            for record in map(json.loads, path.open(encoding="utf-8"))
        }

    failed = False
    checked = 0
    texts: dict[str, str] = {}
    if args.check_facts:
        largest = packs[-1]
        texts = {
            f"{record['doc_id']}:{record['section']}": record["text"]
            for record in map(
                json.loads,
                (ROOT / "data" / "packs" / f"pack-{largest}.jsonl").open(encoding="utf-8"),
            )
        }
    for path in args.queries:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            query = json.loads(line)
            checked += 1
            for pack in packs:
                missing = [
                    citation
                    for citation in query["gold_citations"]
                    if citation not in available[pack]
                ]
                if missing:
                    failed = True
                    print(f"{query['id']} {pack}: missing {missing}")
            if args.check_facts and query.get("gold_facts"):
                cited = " ".join(texts.get(c, "") for c in query["gold_citations"])
                counts = Counter(re.findall(r"\w+", cited.casefold()))
                for fact in query["gold_facts"]:
                    needed = Counter(re.findall(r"\w+", fact.casefold()))
                    if needed and not all(counts[word] >= n for word, n in needed.items()):
                        failed = True
                        print(f"{query['id']} fact not grounded in cited passages: {fact!r}")

    print(
        f"{'FAIL' if failed else 'OK'}: {checked} queries checked against {', '.join(packs)}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
