#!/usr/bin/env python3
"""Build position-sweep archives: same evidence, different location.

Takes the 100K pack and moves the ladder-query source documents as a block to
the start, middle or end. The content is identical; only position changes.

    python research/position_sweep/build_sweep.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from run_benchmarks import load_pack

TARGET_DOCS = {"PER-TLG0527-001-ENG2"}


def main() -> int:
    records = load_pack("100k")
    target = [record for record in records if record["doc_id"] in TARGET_DOCS]
    rest = [record for record in records if record["doc_id"] not in TARGET_DOCS]
    if not target:
        raise SystemExit("target documents are not in the 100K pack")
    output = ROOT / "data" / "topics"
    output.mkdir(parents=True, exist_ok=True)
    for name, position in (("start", 0), ("middle", len(rest) // 2), ("end", len(rest))):
        ordered = rest[:position] + target + rest[position:]
        path = output / f"pos-{name}.jsonl"
        with path.open("w", encoding="utf-8") as handle:
            for record in ordered:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        print(f"{path.name}: target at {name} ({position}/{len(rest)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
