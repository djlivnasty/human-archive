#!/usr/bin/env python3
"""Stage server-side archive packs for the web deployment.

Next.js tracing cannot include files outside the project root, so deployment
copies the packs and manifests into ``web/data``. They remain untracked and
are never sent to the browser.

    python scripts/prepare_web_data.py
    python scripts/prepare_web_data.py --packs 100k,500k,1500k,3500k
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packs", default="100k,500k,1500k")
    parser.add_argument("--topics", default="herculaneum", help="comma-separated topic slices")
    parser.add_argument("--dest", type=Path, default=ROOT / "web" / "data")
    args = parser.parse_args(argv)

    packs_dir = args.dest / "packs"
    manifests_dir = args.dest / "manifests"
    packs_dir.mkdir(parents=True, exist_ok=True)
    manifests_dir.mkdir(parents=True, exist_ok=True)

    for pack in [item.strip() for item in args.packs.split(",") if item.strip()]:
        source = ROOT / "data" / "packs" / f"pack-{pack}.jsonl"
        if not source.exists():
            raise SystemExit(f"missing {source}; run scripts/build_corpus.py pack")
        destination = packs_dir / source.name
        shutil.copy2(source, destination)
        print(f"staged {pack}: {destination.stat().st_size / 1e6:.1f} MB -> {destination}")

    # Manifests are tiny and the overview page reads the 3.5M one even when
    # that pack is not deployed.
    for manifest in sorted((ROOT / "data" / "manifests").glob("*.json")):
        shutil.copy2(manifest, manifests_dir / manifest.name)
    print(f"staged {len(list(manifests_dir.glob('*.json')))} manifests")

    topics_dir = args.dest / "topics"
    topics_dir.mkdir(parents=True, exist_ok=True)
    for topic in [item.strip() for item in args.topics.split(",") if item.strip()]:
        for suffix in (".jsonl", ".json"):
            source = ROOT / "data" / "topics" / f"{topic}{suffix}"
            if source.exists():
                shutil.copy2(source, topics_dir / source.name)
                print(f"staged topic {source.name}")

    results_dir = args.dest / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    for result in sorted((ROOT / "benchmarks" / "results").glob("*.jsonl")):
        shutil.copy2(result, results_dir / result.name)
    print(f"staged {len(list(results_dir.glob('*.jsonl')))} result files")

    city_source = ROOT / "data" / "city"
    if city_source.exists():
        city_dest = args.dest / "city"
        city_dest.mkdir(parents=True, exist_ok=True)
        for item in city_source.glob("*"):
            shutil.copy2(item, city_dest / item.name)
        print(f"staged city data ({len(list(city_dest.glob('*')))} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
