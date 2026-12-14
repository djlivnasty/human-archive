#!/usr/bin/env python3
"""Fetch English translations from Oracc SAAo HTML pages.

The official JSON exports contain no English (confirmed on saa04-json.zip), but
each text page embeds the translation in ``<p class="tr">`` blocks next to the
transliteration. This script enumerates P-numbers per SAA volume, caches the
pages, and writes one record per text to ``data/interim/oracc.jsonl`` in the
shape ``load_aligned_json()`` already understands:

    {"id": "SAA-04-P237549", "lines": [{"line": "tr.1", "translation": "..."}]}

Usage:
    python scripts/fetch_oracc.py --volumes 4 --limit 20
    python scripts/fetch_oracc.py
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "raw" / "oracc" / "html"
OUT = ROOT / "data" / "raw" / "oracc" / "oracc.jsonl"
BASE = "https://oracc.museum.upenn.edu"
USER_AGENT = "TheHumanArchive/0.1 (research corpus; contact: repo owner)"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class TranslationParser(HTMLParser):
    """Collect the text of every ``<p class="tr">`` block, with its label."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.current: list[str] = []
        self.label = ""
        self.in_label = False
        self.blocks: list[tuple[str, str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "p" and "tr" in classes and self.depth == 0:
            self.depth = 1
            self.current = []
            self.label = ""
            return
        if not self.depth:
            return
        if tag in VOID:
            return
        self.depth += 1
        if tag == "span" and "xtr-label" in classes:
            self.in_label = True

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        # Self-closing tags carry no text and must not unbalance the depth.
        return

    def handle_endtag(self, tag: str) -> None:
        if not self.depth:
            return
        self.depth -= 1
        if tag == "span" and self.in_label:
            self.in_label = False
        if self.depth == 0:
            text = " ".join("".join(self.current).split())
            if text:
                label = self.label.strip().strip("()") or str(len(self.blocks) + 1)
                self.blocks.append((label, text))

    def handle_data(self, data: str) -> None:
        if not self.depth:
            return
        if self.in_label:
            self.label += data
        else:
            self.current.append(data)


def fetch(url: str, destination: Path, retries: int = 4) -> bool:
    if destination.exists() and destination.stat().st_size:
        return True
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=60) as response:
                body = response.read()
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(body)
            return True
        except (urllib.error.URLError, TimeoutError, ConnectionError) as exc:
            if attempt == retries - 1:
                print(f"[oracc] failed {url}: {exc}", file=sys.stderr)
                return False
            time.sleep(2**attempt)
    return False


def p_numbers(volume: int) -> list[str]:
    project = f"saao/saa{volume:02d}"
    first = CACHE / f"saa{volume:02d}-corpus-1.html"
    if not fetch(f"{BASE}/{project}/corpus", first):
        return []
    html = first.read_text(encoding="utf-8", errors="replace")
    pmax = max([int(value) for value in re.findall(r'data-pmax="(\d+)"', html)] or [1])
    found = set(re.findall(r"\bP\d{6}\b", html))
    for page in range(2, pmax + 1):
        path = CACHE / f"saa{volume:02d}-corpus-{page}.html"
        if fetch(f"{BASE}/{project}/corpus?page={page}", path):
            found |= set(
                re.findall(
                    r"\bP\d{6}\b", path.read_text(encoding="utf-8", errors="replace")
                )
            )
    return sorted(found)


def translations(volume: int, p_number: str, workers_delay: float = 0.0) -> list[tuple[str, str]]:
    project = f"saao/saa{volume:02d}"
    page = CACHE / f"saa{volume:02d}" / f"{p_number}.html"
    if workers_delay:
        time.sleep(workers_delay)
    if not fetch(f"{BASE}/{project}/{p_number}", page):
        return []
    parser = TranslationParser()
    parser.feed(page.read_text(encoding="utf-8", errors="replace"))
    # Oracc repeats labels across surfaces; keep loci unique per document.
    seen: dict[str, int] = {}
    unique: list[tuple[str, str]] = []
    for label, text in parser.blocks:
        seen[label] = seen.get(label, 0) + 1
        suffix = "" if seen[label] == 1 else f".{seen[label]}"
        unique.append((f"{label}{suffix}", text))
    return unique


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--volumes", default="1-21", help="SAA volume range, e.g. 4 or 1-21")
    parser.add_argument("--limit", type=int, default=0, help="cap texts per volume (0 = all)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args(argv)

    start, _, end = args.volumes.partition("-")
    volumes = range(int(start), int(end or start) + 1)

    jobs: list[tuple[int, str]] = []
    for volume in volumes:
        numbers = p_numbers(volume)
        if args.limit:
            numbers = numbers[: args.limit]
        print(f"[oracc] SAA {volume:02d}: {len(numbers)} texts", file=sys.stderr)
        jobs.extend((volume, number) for number in numbers)

    records = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {
            pool.submit(translations, volume, number): (volume, number)
            for volume, number in jobs
        }
        done = 0
        for future in as_completed(futures):
            volume, number = futures[future]
            blocks = future.result()
            done += 1
            if blocks:
                records.append(
                    {
                        "id": f"SAA-{volume:02d}-{number}",
                        "lines": [{"line": f"tr.{label}", "translation": text} for label, text in blocks],
                    }
                )
            if done % 100 == 0:
                print(f"[oracc] {done}/{len(jobs)} pages, {len(records)} with translations", file=sys.stderr)

    records.sort(key=lambda record: record["id"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    print(f"[oracc] wrote {len(records)} texts -> {args.output}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
