#!/usr/bin/env python3
"""Export the passage text behind every flagship citation.

The workbench shows a badge per citation; this lets the reader expand the
actual passage instead of trusting the percentage.

    python scripts/export_flagship_passages.py
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLAGSHIP = ROOT / "web" / "data" / "flagship"
PACK = ROOT / "data" / "packs" / "pack-3500k.jsonl"


def main() -> int:
    passages = {
        f"{record['doc_id']}:{record['section']}": record["text"]
        for record in map(json.loads, PACK.open(encoding="utf-8"))
    }
    citations: set[str] = set()
    for path in FLAGSHIP.glob("q-*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        citations |= {
            result["citation"] for result in data["gate"]["results"]
        }
    exported = {
        citation: passages[citation][:400]
        for citation in sorted(citations)
        if citation in passages
    }
    missing = sorted(citations - set(exported))
    output = FLAGSHIP / "passages.json"
    output.write_text(json.dumps(exported, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {output}: {len(exported)} passages, missing {missing}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
