#!/usr/bin/env python3
"""Build LOC-R candidate-attribution queries.

Free-form reconstruction failed to recover a held-out column's specifics, so
this turns the task into a verifiable binary judgment:

    one column is missing; here is a candidate statement; does it most likely
    come from the missing column?  YES / NO, then cite the columns used.

Half the candidates are verbatim claims from the held-out column, half are
verbatim claims from other columns of the same edition. The mismatch pack
removes the adjacent columns, so a model that only pattern-matches the local
neighborhood loses its evidence.

    python scripts/build_locr_choice.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERIES = ROOT / "benchmarks" / "queries"

# (candidate text, belongs to the held-out column?, actual source column)
CANDIDATES: dict[int, list[tuple[str, bool, int]]] = {
    16: [
        ("by means of practical wisdom they approach perfection", True, 16),
        ("it accomplishes within us all that pertains to it", True, 16),
        ("it cannot fully complete nature", True, 16),
        ("impulses exist by nature", False, 15),
        ("we will not grasp it if we depart from ourselves and from our own nature", False, 17),
        ("the technical fulfilment is lame and lacking", False, 18),
    ],
    18: [
        ("being practical wisdom about that, it is also about this", True, 18),
        ("the person concerned with the mechanical arts is very distant from such a thing", True, 18),
        ("the technical fulfilment is, so to speak, lame and lacking", True, 18),
        ("the remaining arts are perfect in one respect but deficient in another", False, 17),
        ("we will no longer be inferior to them in any respect", False, 19),
        ("there will be neither anything good nor anything bad", False, 20),
    ],
    19: [
        ("we will need none of them", True, 19),
        ("having been instructed through research or learning", True, 19),
        ("possessing the same practical wisdom as they do", True, 19),
        ("it cannot fully complete nature", False, 16),
        ("the technical fulfilment is lame", False, 18),
        ("happiness will be increased or diminished", False, 20),
    ],
}


def main() -> int:
    QUERIES.mkdir(parents=True, exist_ok=True)
    total = 0
    for target, candidates in CANDIDATES.items():
        path = QUERIES / f"locr-choice-col{target}.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for index, (text, is_true, source) in enumerate(candidates):
                citations = (
                    [f"VC-PHERC1667:col.{target - 1}", f"VC-PHERC1667:col.{target + 1}"]
                    if is_true
                    else [f"VC-PHERC1667:col.{source}"]
                )
                query = {
                    "id": f"C-{target:04d}-{chr(ord('a') + index)}",
                    "category": "lacuna_reconstruction",
                    "query": (
                        f"One column (col. {target}) is missing from this edition of "
                        "PHerc. 1667; the surrounding columns survive. Candidate "
                        f'statement: "{text}". Does this statement most likely come '
                        f"from the missing col. {target}? Begin your answer with YES "
                        f"(it comes from col. {target}) or NO (it comes from elsewhere "
                        "in the edition), then cite the columns that support your "
                        "judgment."
                    ),
                    "gold_answer": (
                        f"YES, this belongs to the missing col. {target}."
                        if is_true
                        else f"NO, this comes from col. {source}."
                    ),
                    "gold_choice": is_true,
                    "gold_citations": citations,
                    "difficulty": "hard",
                    "notes": f"LOC-R attribution; source col. {source}.",
                }
                handle.write(json.dumps(query, ensure_ascii=False) + "\n")
                total += 1
        print(f"{path.name}: {len(candidates)} candidates")
    print(f"total: {total}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
