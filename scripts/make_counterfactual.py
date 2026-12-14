#!/usr/bin/env python3
"""Deterministically rename entities across the corpus for the counterfactual arm.

Why: a model can answer from memorized weights. If every historical figure,
city, and treatise is renamed *consistently across every document*, memorized
answers no longer match; only a model actually reading the in-context archive
can answer. This is the counterfactual control for the Lost Library Lab.

Rules:
  * longest key first, word-bounded, case-insensitive matching;
  * a single pass, so replacements are never re-swapped;
  * case is preserved (Plato -> Diodes, PLATO -> DIODES);
  * replacements must not collide with any original or with each other;
  * after swapping, no original entity may remain.

The mapping is a curated artifact. The starter file is deliberately made of
invented names so they cannot collide with real entities in the corpus.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import asdict, replace
from pathlib import Path
from typing import Any, Iterable, Protocol, TypeVar

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAPPING = ROOT / "data" / "counterfactual_entities.json"


class SectionLike(Protocol):
    doc_id: str
    section: str
    text: str
    source: str
    license: str


S = TypeVar("S", bound=SectionLike)


def compile_swap(mapping: dict[str, str]) -> re.Pattern[str]:
    keys = sorted(mapping, key=len, reverse=True)
    return re.compile(r"\b(?:" + "|".join(re.escape(key) for key in keys) + r")\b", re.IGNORECASE)


def validate_mapping(mapping: dict[str, str]) -> None:
    if not mapping:
        raise ValueError("the counterfactual mapping is empty")
    folded_keys = {key.casefold() for key in mapping}
    for original, replacement in mapping.items():
        if not original.strip() or not replacement.strip():
            raise ValueError("mapping keys and values must be non-empty")
        if original == replacement:
            raise ValueError(f"{original!r} maps to itself")
        if replacement.casefold() in folded_keys:
            raise ValueError(f"replacement {replacement!r} collides with an original entity")
    swap = compile_swap(mapping)
    for original, replacement in mapping.items():
        hits = [match.group(0) for match in swap.finditer(replacement)]
        if hits:
            raise ValueError(f"replacement {replacement!r} contains original entity {hits}")


def load_mapping(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or not all(
        isinstance(key, str) and isinstance(value, str) for key, value in data.items()
    ):
        raise ValueError(f"{path} must be a JSON object of string -> string")
    validate_mapping(data)
    return data


def _match_case(source: str, replacement: str) -> str:
    if source.isupper():
        return replacement.upper()
    if source[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


def swap_text(text: str, swap: re.Pattern[str], mapping: dict[str, str]) -> str:
    folded = {key.casefold(): value for key, value in mapping.items()}

    def substitute(match: re.Match[str]) -> str:
        source = match.group(0)
        return _match_case(source, folded[source.casefold()])

    return swap.sub(substitute, text)


def swap_sections(sections: Iterable[S], mapping: dict[str, str]) -> list[S]:
    swap = compile_swap(mapping)
    swapped: list[S] = []
    for section in sections:
        swapped.append(replace(section, text=swap_text(section.text, swap, mapping)))
    return swapped


def verify_swapped(
    original: Iterable[SectionLike], swapped: Iterable[SectionLike], mapping: dict[str, str]
) -> None:
    swap = compile_swap(mapping)
    pairs = list(zip(original, swapped))
    if not pairs:
        raise ValueError("nothing to verify")
    changed = 0
    for before, after in pairs:
        if (before.doc_id, before.section) != (after.doc_id, after.section):
            raise ValueError(f"section alignment changed at {before.doc_id}:{before.section}")
        if before.text != after.text:
            changed += 1
        for match in swap.finditer(after.text):
            raise ValueError(
                f"residual original entity {match.group(0)!r} at {after.doc_id}:{after.section}"
            )
    if changed == 0:
        raise ValueError("the mapping changed nothing; check spelling and corpus coverage")


def verify_mapped_against_corpus(mapping: dict[str, str], sections: Iterable[SectionLike]) -> None:
    """A replacement that already exists in the corpus makes the swap ambiguous."""
    haystack = "\n".join(section.text for section in sections).casefold()
    for replacement in mapping.values():
        if replacement.casefold() in haystack:
            raise ValueError(f"replacement {replacement!r} already appears in the corpus")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mapping", type=Path, default=DEFAULT_MAPPING)
    parser.add_argument("--input", type=Path, help="optional JSONL pack to swap")
    parser.add_argument("--output", type=Path, help="where to write the swapped JSONL")
    args = parser.parse_args(argv)

    mapping = load_mapping(args.mapping)
    print(f"mapping OK: {len(mapping)} entities", file=sys.stderr)
    if not args.input:
        return 0
    if not args.output:
        parser.error("--output is required with --input")

    from build_corpus import Section

    records = [
        json.loads(line)
        for line in args.input.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    original = [Section.from_record(record) for record in records]
    verify_mapped_against_corpus(mapping, original)
    swapped = swap_sections(original, mapping)
    verify_swapped(original, swapped, mapping)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for section in swapped:
            handle.write(json.dumps(asdict(section), ensure_ascii=False) + "\n")
    print(f"wrote {len(swapped)} sections -> {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
