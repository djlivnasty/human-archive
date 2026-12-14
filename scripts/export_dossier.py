#!/usr/bin/env python3
"""Export one ledger hypothesis as a Markdown research dossier.

Includes the claim, status, evidence table with passages and chronology,
unresolved citations, and an explicit statement of what the entry does not
show. This is the format a scholar can paste into a working note.

    python scripts/export_dossier.py --id Q-0001 --out research/dossiers/Q-0001.md
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "web" / "data" / "hypotheses.json"
CHRONOLOGY = ROOT / "data" / "manifests" / "chronology.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)

    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    chronology = (
        json.loads(CHRONOLOGY.read_text(encoding="utf-8"))
        if CHRONOLOGY.exists()
        else {}
    )
    entry = next(
        (item for item in ledger["hypotheses"] if item["id"] == args.id), None
    )
    if entry is None:
        raise SystemExit(f"unknown hypothesis {args.id}")

    lines = [
        f"# {entry['title']}",
        "",
        f"**Status:** {entry['status']} ({entry['badge']}) · "
        f"**confidence:** min {entry['confidence']['min']:.2f}, "
        f"mean {entry['confidence']['mean']:.2f}",
        "",
        "## Claim",
        "",
        entry["claim"],
        "",
        "## Research question",
        "",
        entry["query"],
        "",
        "## Evidence",
        "",
        "| Citation | Author / work | Date | Support | Passage |",
        "|---|---|---|---:|---|",
    ]
    for citation in entry["citations"]:
        doc_id = citation["citation"].split(":")[0]
        meta = chronology.get(doc_id, {})
        passage = (citation.get("passage") or "not available").replace("|", "/").replace("\n", " ")
        lines.append(
            f"| {citation['citation']} | {meta.get('author', '?')} / "
            f"{meta.get('work', '?')} | {meta.get('date', '?')} | "
            f"{citation.get('support') if citation.get('support') is not None else citation['badge']} | "
            f"{passage[:220]} |"
        )

    lines += ["", "## Unresolved citations", ""]
    lines += [f"- {item}" for item in entry["unresolved"]] or ["- none"]
    lines += [
        "",
        "## Source chronology",
        "",
    ]
    for doc_id in sorted({c["citation"].split(":")[0] for c in entry["citations"]}):
        meta = chronology.get(doc_id)
        if meta:
            lines.append(
                f"- **{doc_id}** - {meta['author']}, *{meta['work']}*, "
                f"{meta['date']} ({meta['uncertainty']}; {meta['authenticity']}). "
                f"{meta['provenance']}."
            )
        else:
            lines.append(f"- **{doc_id}** - chronology not recorded.")

    lines += [
        "",
        "## What this does not show",
        "",
        "- A high support score means the passage supports the claim as phrased; "
        "it does not make the claim historically true.",
        "- Unresolved citations are not evidence; they are tags the archive does not contain.",
        "- No independent scholar has reviewed this entry.",
        "",
        "## Provenance",
        "",
        entry["provenance"],
        "",
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
