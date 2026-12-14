#!/usr/bin/env python3
"""Build Leave-One-Column-Out Reconstruction packs and queries.

For each target column T of PHerc. 1667:

  true      the topic slice with col. T removed
  mismatch  the topic slice with col. T-1, T, T+1 removed (no local context)

Both arms get the identical prompt, so the only variable is the archive around
the gap. Gold facts come from the real column; gold citations are its
neighbors.

    python scripts/build_locr_packs.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOPICS = ROOT / "data" / "topics"
QUERIES = ROOT / "benchmarks" / "queries"
SOURCE = TOPICS / "herculaneum.jsonl"
DOC_ID = "VC-PHERC1667"

GOLD: dict[int, dict] = {
    16: {
        "answer": (
            "By means of practical wisdom they approach completion. Moving from these "
            "things to the [uncertain word], it accomplishes within us everything that "
            "pertains to it, even though it cannot fully complete nature, and it handed "
            "something over under [the next word, now lost]."
        ),
        "facts": [
            "practical wisdom",
            "approach perfection",
            "accomplishes within us all that pertains to it",
            "cannot fully complete nature",
            "provided",
        ],
        "citations": ["VC-PHERC1667:col.15", "VC-PHERC1667:col.17"],
    },
    18: {
        "answer": (
            "The same practical wisdom that is about that is also about this. The "
            "person concerned with the mechanical arts seems to me to be very distant "
            "from such a thing, and to have a technical fulfilment that is, so to "
            "speak, lame and lacking."
        ),
        "facts": ["practical wisdom", "mechanical arts", "very distant", "lame", "lacking"],
        "citations": ["VC-PHERC1667:col.17", "VC-PHERC1667:col.19"],
    },
    19: {
        "answer": (
            "We will need none of them. Once we have been instructed through research "
            "or learning, we will no longer be inferior to them in any respect, doing "
            "the appropriate actions as they do and having the same practical wisdom "
            "as they do."
        ),
        "facts": [
            "need none",
            "research or learning",
            "no longer be inferior",
            "appropriate actions",
            "same practical wisdom",
        ],
        "citations": ["VC-PHERC1667:col.18", "VC-PHERC1667:col.20"],
    },
}


def main() -> int:
    records = [
        json.loads(line)
        for line in SOURCE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    TOPICS.mkdir(parents=True, exist_ok=True)
    QUERIES.mkdir(parents=True, exist_ok=True)

    for target, gold in GOLD.items():
        arms = {
            "true": {f"col.{target}"},
            "mismatch": {f"col.{target - 1}", f"col.{target}", f"col.{target + 1}"},
        }
        for arm, removed in arms.items():
            kept = [
                record
                for record in records
                if not (record["doc_id"] == DOC_ID and record["section"] in removed)
            ]
            path = TOPICS / f"locr-col{target}-{arm}.jsonl"
            with path.open("w", encoding="utf-8") as handle:
                for record in kept:
                    handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            (TOPICS / f"locr-col{target}-{arm}.json").write_text(
                json.dumps(
                    {
                        "topic": f"locr-col{target}-{arm}",
                        "sections": len(kept),
                        "tokens_proxy": sum(int(r.get("tokens", 0)) for r in kept),
                        "removed": sorted(removed),
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            print(f"{path.name}: {len(kept)} sections, removed {sorted(removed)}")

        query = {
            "id": f"R-{target:04d}",
            "category": "lacuna_reconstruction",
            "query": (
                f"One column (col. {target}) is missing from this edition of PHerc. 1667. "
                "Reconstruct the missing column's argument as far as the surviving "
                "columns determine it. Cite the columns you rely on and mark "
                "restorations you are unsure of."
            ),
            "gold_answer": gold["answer"],
            "gold_facts": gold["facts"],
            "gold_citations": gold["citations"],
            "difficulty": "hard",
            "notes": "LOC-R held-out column; mismatch arm removes the adjacent context.",
        }
        (QUERIES / f"locr-col{target}.jsonl").write_text(
            json.dumps(query, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(f"locr-col{target}.jsonl: {query['id']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
