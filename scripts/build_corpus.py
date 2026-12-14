#!/usr/bin/env python3
"""Build the deterministically tagged Human Archive corpus.

Pipeline
--------
fetch -> extract -> normalize -> dedupe -> tag -> pack (nested ladder) -> manifest
                                                     \\-> counterfactual clone

Every section renders as ``[DOC_ID:SECTION] text`` and every pack is a prefix
of the next larger pack. That makes the 100K/500K/1.5M/3.5M ladder a pure
context-length ablation and lets the provider reuse prefix caches.

Usage
-----
    python scripts/build_corpus.py fetch
    python scripts/build_corpus.py pack
    python scripts/build_corpus.py counterfactual
    python scripts/build_corpus.py verify
"""

from __future__ import annotations

import argparse
import hashlib
import html.entities
import json
import re
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET
from collections import Counter, deque
from dataclasses import asdict, dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Iterator

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
INTERIM = ROOT / "data" / "interim"
PACKS = ROOT / "data" / "packs"
MANIFESTS = ROOT / "data" / "manifests"

# The SubQ tokenizer is not public. We measure with the largest of two common
# proxies and add 5% headroom, then cap input packs well below the 4M window.
TOKEN_HEADROOM = 1.05
INPUT_CEILING = 3_500_000
# Whole sections are packed, so cap them: one 300K-token section could starve a
# pack. Oversized sections are split into numbered parts.
MAX_SECTION_TOKENS = 4_000

TARGETS = {
    "100k": 100_000,
    "500k": 500_000,
    "1500k": 1_500_000,
    "3500k": 3_500_000,
    # Calibration rung: proxy tokens overestimate by ~11%, so this lands near
    # 3.4M actual tokens and exercises the 4M window without invalidating 3500k.
    "3800k": 3_800_000,
}


@dataclass(frozen=True)
class SourceSpec:
    """One logical corpus slice. ``target`` drives the weighted pack order."""

    name: str
    target: int
    license: str
    kind: str  # tei | json | text
    roots: tuple[str, ...]
    lang: str | None = None  # filename filter for TEI editions (eng, grc...)


SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        name="perseus_eng",
        target=2_400_000,
        license="CC BY-SA 4.0",
        kind="tei",
        roots=("perseus-greek", "perseus-latin"),
        lang="eng",
    ),
    SourceSpec(
        name="oracc_eng",
        target=600_000,
        license="CC BY-SA 3.0 (SAAo editions)",
        kind="json",
        roots=("oracc",),
    ),
    SourceSpec(
        name="greek_wit",
        target=500_000,
        license="per text (see DATA_LICENSES.md)",
        kind="tei",
        roots=("first1k", "perseus-greek"),
        lang="grc",
    ),
    SourceSpec(
        name="vesuvius",
        target=15_000,
        license="arXiv 2606.29085v1 (see DATA_LICENSES.md)",
        kind="text",
        roots=("vesuvius",),
    ),
)

DOC_PREFIXES = {"perseus-greek": "PER", "perseus-latin": "PER", "first1k": "F1K"}


# -- token accounting ------------------------------------------------------


def _load_encodings() -> list[Any]:
    try:
        import tiktoken
    except ImportError:
        return []
    loaded = []
    for name in ("o200k_base", "cl100k_base"):
        try:
            loaded.append(tiktoken.get_encoding(name))
        except Exception:  # noqa: BLE001 - offline or missing BPE file
            continue
    return loaded


_ENCODINGS = _load_encodings()
TOKENIZER_NAME = (
    "max(o200k_base, cl100k_base) x 1.05" if _ENCODINGS else "chars/3.5 x 1.05"
)


@lru_cache(maxsize=1_000_000)
def count_tokens(text: str) -> int:
    if _ENCODINGS:
        return int(max(len(enc.encode(text)) for enc in _ENCODINGS) * TOKEN_HEADROOM)
    return int(len(text) / 3.5 * TOKEN_HEADROOM)


# -- sections --------------------------------------------------------------


@dataclass(frozen=True)
class Section:
    doc_id: str  # neutral and stable: PER-TLG0012-001-ENG1, SAA-04-012
    section: str  # canonical locus: 1.2, col.3, r.5
    text: str
    source: str
    license: str

    def render(self) -> str:
        return f"[{self.doc_id}:{self.section}] {self.text}"

    def as_record(self, tokens: int) -> dict[str, Any]:
        record = asdict(self)
        record["tokens"] = tokens
        record["sha256"] = hashlib.sha256(self.text.encode()).hexdigest()
        return record

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> "Section":
        return cls(
            doc_id=record["doc_id"],
            section=record["section"],
            text=record["text"],
            source=record["source"],
            license=record["license"],
        )


_WHITESPACE = re.compile(r"\s+")


def normalize(text: str) -> str:
    return _WHITESPACE.sub(" ", unicodedata.normalize("NFKC", text)).strip()


def _slug(raw: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", str(raw)).strip("-").upper()


# -- TEI (Perseus / First1KGreek) ------------------------------------------


SKIP_TEI = {
    "note",
    "app",
    "bibl",
    "fw",
    "witDetail",
    "del",
    "milestone",
    "pb",
    "cb",
}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(elem: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in elem if _local(child.tag) == name]


def _find(elem: ET.Element, name: str) -> ET.Element | None:
    for node in elem.iter():
        if _local(node.tag) == name:
            return node
    return None


def _collect_text(elem: ET.Element) -> str:
    """Text of ``elem`` minus notes/apparatus, with gaps rendered as [...]."""
    out: list[str] = []

    def walk(node: ET.Element) -> None:
        local = _local(node.tag)
        if local in SKIP_TEI:
            return
        if local == "gap":
            out.append(" [...] ")
            return
        if node.text:
            out.append(node.text)
        for child in node:
            walk(child)
            if child.tail:
                out.append(child.tail)

    walk(elem)
    return normalize("".join(out))


_EDITION_LABEL = re.compile(
    r"^(?:tlg[\w.-]+|(?:grc|eng|lat|opp|1st1k)\d*)$", re.IGNORECASE
)


def _locus(label: str | None) -> str | None:
    """Perseus stores full CTS URNs in ``n``; keep only the citation tail."""
    if not label:
        return None
    tail = label.split(":")[-1]
    parts = tail.split(".")
    if len(parts) > 3:
        tail = ".".join(parts[3:])
    if _EDITION_LABEL.match(tail):
        return None
    return tail or None


def _split_text(text: str, limit: int = MAX_SECTION_TOKENS) -> Iterator[str]:
    # Tokens are never more numerous than characters, so this short-circuits
    # the tokenizer for most sections.
    if len(text) <= limit or count_tokens(text) <= limit:
        yield text
        return
    budget = int(limit * 3.5)  # conservative chars per proxy token
    chunk: list[str] = []
    size = 0
    for word in text.split():
        if chunk and size + len(word) + 1 > budget:
            yield " ".join(chunk)
            chunk, size = [], 0
        chunk.append(word)
        size += len(word) + 1
    if chunk:
        yield " ".join(chunk)


def _emit(
    doc_id: str, locus: str, text: str, source: str, license: str
) -> Iterator[Section]:
    pieces = list(_split_text(text))
    for index, piece in enumerate(pieces, 1):
        suffix = "" if len(pieces) == 1 else f".{index}"
        yield Section(doc_id, f"{locus}{suffix}", piece, source, license)


def tei_doc_id(path: Path, prefix: str) -> str:
    parts = path.stem.split(".")
    if len(parts) >= 2 and parts[0].startswith("tlg") and parts[1].startswith("tlg"):
        author = parts[0][3:]
        work = parts[1][3:]
        edition = ".".join(parts[2:]).lower() if len(parts) > 2 else "unk"
        tag = _slug(edition).replace("PERSEUS", "").strip("-") or "UNK"
        return f"{prefix}-TLG{author}-{work}-{tag}"
    return f"{prefix}-{_slug(path.stem)}"


def _tei_sections(
    elem: ET.Element, path: list[str], doc_id: str, source: str, license: str
) -> Iterator[Section]:
    divs = _children(elem, "div")
    for div in divs:
        label = _locus(div.get("n") or div.get("subtype"))
        child_path = path + [label] if label else path
        if not _children(div, "div"):
            text = _collect_text(div)
            if text:
                yield from _emit(
                    doc_id, ".".join(child_path) or "body", text, source, license
                )
        else:
            # Mixed content in a branching div is rare; the leaf text wins.
            yield from _tei_sections(div, child_path, doc_id, source, license)
    if not divs and not path:
        text = _collect_text(elem)
        if text:
            yield from _emit(doc_id, "body", text, source, license)


def _parse_tei(path: Path) -> ET.Element | None:
    try:
        return ET.parse(path).getroot()
    except ET.ParseError as first:
        # Perseus files occasionally contain HTML entities (&mdash;) or
        # project entities (&Perseus.publish;) that XML does not define.
        raw = path.read_text(encoding="utf-8", errors="replace")

        def replace(match: re.Match[str]) -> str:
            name = match.group(1)
            if name in {"amp", "lt", "gt", "quot", "apos"}:
                return match.group(0)
            return (
                html.entities.html5.get(name + ";")
                or html.entities.html5.get(name)
                or ""
            )

        fixed = re.sub(r"&([A-Za-z][\w.]*);", replace, raw)
        end = fixed.rfind("</TEI>")
        if end != -1:
            fixed = fixed[: end + len("</TEI>")]
        try:
            return ET.fromstring(fixed)
        except ET.ParseError as second:
            log(f"skip malformed TEI {path}: {first}; after entity repair: {second}")
            return None


def load_tei(path: Path, spec: SourceSpec, prefix: str) -> Iterator[Section]:
    root = _parse_tei(path)
    if root is None:
        return
    body = _find(root, "body")
    if body is None:
        return
    doc_id = tei_doc_id(path, prefix)
    yield from _tei_sections(body, [], doc_id, spec.name, spec.license)


# -- aligned English translations (Nabu / Oracc) --------------------------


TRANSLATION_KEYS = ("translation", "english", "text_en", "en", "translation_en")
ID_KEYS = ("id", "text_id", "oracc_id", "composite_id", "artifact_id", "museum_no")


def _pick(record: dict[str, Any], keys: Iterable[str]) -> Any:
    lowered = {str(key).lower(): value for key, value in record.items()}
    for key in keys:
        value = lowered.get(key.lower())
        if value:
            return value
    return None


def _iter_json_records(path: Path) -> Iterator[dict[str, Any]]:
    if path.suffix.lower() == ".jsonl":
        with path.open(encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if isinstance(record, dict):
                    yield record
        return
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except json.JSONDecodeError:
        return
    if isinstance(data, list):
        yield from (item for item in data if isinstance(item, dict))
    elif isinstance(data, dict):
        for key in ("texts", "records", "lines", "data", "composites"):
            value = data.get(key)
            if isinstance(value, list):
                yield from (item for item in value if isinstance(item, dict))
                return
        yield data


def load_aligned_json(path: Path, spec: SourceSpec) -> Iterator[Section]:
    """Adapter for pre-aligned English JSON/JSONL.

    Accepted shapes (first match wins):
      {"id": "SAA 04 012", "translation": "..."}
      {"text_id": ..., "lines": [{"line": "r.5", "translation": "..."}]}
      {"id": ..., "english": ...}
    Raw Oracc corpusjson has no English; do not feed it here.
    """
    for record in _iter_json_records(path):
        doc_id = _doc_id("ORA", _pick(record, ID_KEYS) or path.stem)
        lines = record.get("lines")
        if isinstance(lines, list):
            for index, line in enumerate(lines, 1):
                if not isinstance(line, dict):
                    continue
                text = _pick(line, TRANSLATION_KEYS)
                if not text:
                    continue
                locus = line.get("line") or line.get("label") or line.get("n") or str(index)
                locus = re.sub(r"\s+", ".", str(locus))
                yield from _emit(
                    doc_id, locus, normalize(str(text)), spec.name, spec.license
                )
        else:
            text = _pick(record, TRANSLATION_KEYS)
            if text:
                yield from _emit(
                    doc_id, "1", normalize(str(text)), spec.name, spec.license
                )


def _doc_id(prefix: str, raw: Any) -> str:
    return f"{prefix}-{_slug(raw)}"


# -- Vesuvius Challenge transcriptions ------------------------------------


_COLUMN = re.compile(r"(?im)^\s*\[?col(?:umn)?\.?\s*(-?\d+)")


def load_vesuvius(path: Path, spec: SourceSpec) -> Iterator[Section]:
    text = path.read_text(encoding="utf-8", errors="replace")
    if not text.strip():
        return
    doc_id = _doc_id("VC", path.stem)
    markers = list(_COLUMN.finditer(text))
    if not markers:
        yield from _emit(doc_id, "text", normalize(text), spec.name, spec.license)
        return
    if markers[0].start() > 0:
        head = normalize(text[: markers[0].start()])
        if head:
            yield from _emit(doc_id, "preface", head, spec.name, spec.license)
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        chunk = normalize(text[marker.start() : end])
        if chunk:
            yield from _emit(
                doc_id, f"col.{marker.group(1)}", chunk, spec.name, spec.license
            )


# -- loading ---------------------------------------------------------------


def _load_file(path: Path, spec: SourceSpec, root_name: str) -> Iterator[Section]:
    suffix = path.suffix.lower()
    if spec.kind == "tei":
        if suffix != ".xml":
            return
        if spec.lang and spec.lang not in path.name.lower():
            return
        yield from load_tei(path, spec, DOC_PREFIXES.get(root_name, "DOC"))
    elif spec.kind == "json":
        if suffix not in (".json", ".jsonl"):
            return
        yield from load_aligned_json(path, spec)
    elif spec.kind == "text":
        if suffix not in (".txt", ".md"):
            return
        yield from load_vesuvius(path, spec)


def load_all() -> list[Section]:
    sections: list[Section] = []
    for spec in SOURCES:
        found = 0
        for root_name in spec.roots:
            root = RAW / root_name
            if not root.exists():
                log(f"skip {spec.name}: {root} missing")
                continue
            for path in sorted(item for item in root.rglob("*") if item.is_file()):
                for section in _load_file(path, spec, root_name):
                    sections.append(section)
                    found += 1
        log(f"{spec.name}: {found} sections")
    return sections


def dedupe(sections: Iterable[Section]) -> list[Section]:
    seen: set[str] = set()
    unique: list[Section] = []
    for section in sections:
        digest = hashlib.sha256(section.text.encode()).hexdigest()
        if digest in seen:
            continue
        seen.add(digest)
        unique.append(section)
    return unique


def unique_loci(sections: Iterable[Section]) -> list[Section]:
    """Make [DOC_ID:SECTION] unique within a document.

    TEI divisions repeat labels (drama choruses are all ``choral.1``), which
    would make citations ambiguous. Repeats get ``#2``, ``#3``...
    """
    seen: Counter[tuple[str, str]] = Counter()
    unique: list[Section] = []
    for section in sections:
        key = (section.doc_id, section.section)
        seen[key] += 1
        if seen[key] == 1:
            unique.append(section)
        else:
            unique.append(replace(section, section=f"{section.section}#{seen[key]}"))
    return unique


# -- ordering and packing --------------------------------------------------


def _document_key(doc_id: str) -> str:
    """Stable pseudo-random document order.

    Lexicographic doc IDs cluster by project prefix (all PER-PHI before
    PER-TLG), which can fill a source's whole token budget with one
    sub-collection. Hashing the doc id interleaves documents deterministically
    while keeping each document's sections contiguous.
    """
    return hashlib.sha256(doc_id.encode()).hexdigest()


def weighted_order(sections: list[Section], specs: tuple[SourceSpec, ...]) -> list[Section]:
    """Deterministic token-proportional interleave.

    At each step take the source furthest below its target share, so every
    prefix of the order keeps the intended source mix.
    """
    targets = {spec.name: spec.target for spec in specs}
    queues: dict[str, deque[Section]] = {}
    for spec in specs:
        bucket = [section for section in sections if section.source == spec.name]
        bucket.sort(key=lambda section: (_document_key(section.doc_id), section.section))
        queues[spec.name] = deque(bucket)
    consumed = {name: 0 for name in queues}
    order: list[Section] = []
    while True:
        available = [name for name in queues if queues[name]]
        if not available:
            return order
        name = min(available, key=lambda item: (consumed[item] / targets[item], item))
        section = queues[name].popleft()
        consumed[name] += count_tokens(section.render())
        order.append(section)


def pack_chain(
    ordered: list[Section], targets: dict[str, int] = TARGETS
) -> dict[str, list[tuple[Section, int]]]:
    """Nested ladder: each smaller pack is an exact prefix of the larger one."""
    measured = [(section, count_tokens(section.render())) for section in ordered]
    packs: dict[str, list[tuple[Section, int]]] = {}
    used = 0
    cursor = 0
    for name, target in sorted(targets.items(), key=lambda item: item[1]):
        while cursor < len(measured) and used + measured[cursor][1] <= target:
            used += measured[cursor][1]
            cursor += 1
        packs[name] = measured[:cursor]
    return packs


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def write_pack(
    name: str,
    entries: list[tuple[Section, int]],
    *,
    directory: Path = PACKS,
    manifest_dir: Path = MANIFESTS,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    directory.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)
    path = directory / f"pack-{name}.jsonl"
    source_counts: Counter[str] = Counter()
    source_tokens: Counter[str] = Counter()
    licenses: set[str] = set()
    with path.open("w", encoding="utf-8") as handle:
        for section, tokens in entries:
            source_counts[section.source] += 1
            source_tokens[section.source] += tokens
            licenses.add(section.license)
            handle.write(json.dumps(section.as_record(tokens), ensure_ascii=False) + "\n")
    manifest = {
        "pack": name,
        "file": str(path.relative_to(ROOT)),
        "target_tokens": TARGETS.get(name),
        "sections": len(entries),
        "tokens_proxy": sum(tokens for _, tokens in entries),
        "tokenizer": TOKENIZER_NAME,
        "headroom": TOKEN_HEADROOM,
        "sources": dict(sorted(source_counts.items())),
        "source_tokens": dict(sorted(source_tokens.items())),
        "licenses": sorted(licenses),
        "sha256": sha256_file(path),
        **(extra or {}),
    }
    (manifest_dir / f"pack-{name}.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    log(
        f"pack {name}: {manifest['sections']} sections, "
        f"{manifest['tokens_proxy']:,} proxy tokens -> {path.relative_to(ROOT)}"
    )
    return manifest


# -- commands --------------------------------------------------------------


REPOS = {
    "perseus-greek": "https://github.com/PerseusDL/canonical-greekLit.git",
    "perseus-latin": "https://github.com/PerseusDL/canonical-latinLit.git",
    "first1k": "https://github.com/OpenGreekAndLatin/First1KGreek.git",
    "nabu": "https://github.com/arvicco/nabu.git",
}


def cmd_fetch(_: argparse.Namespace) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    for name, url in REPOS.items():
        destination = RAW / name
        if destination.exists():
            log(f"skip {name}: {destination.relative_to(ROOT)} exists")
            continue
        log(f"clone {url} -> {destination.relative_to(ROOT)}")
        subprocess.run(
            ["git", "clone", "--depth", "1", url, str(destination)], check=True
        )
    log(
        "manual downloads next: Oracc English HTML -> data/raw/oracc/, "
        "Vesuvius transcriptions -> data/raw/vesuvius/ (see data/raw/README.md)"
    )


def cmd_pack(_: argparse.Namespace) -> None:
    sections = unique_loci(dedupe(load_all()))
    if not sections:
        raise SystemExit(
            "no source sections found: run `fetch` and add the manual downloads"
        )
    ordered = weighted_order(sections, SOURCES)
    packs = pack_chain(ordered)
    for name in TARGETS:
        write_pack(name, packs[name])
    largest = packs["3500k"][-1][0].doc_id if packs["3500k"] else None
    (MANIFESTS / "corpus.json").write_text(
        json.dumps(
            {
                "sections_total": len(sections),
                "sections_packed": {name: len(pack) for name, pack in packs.items()},
                "tokens_proxy": {
                    name: sum(tokens for _, tokens in pack) for name, pack in packs.items()
                },
                "input_ceiling": INPUT_CEILING,
                "last_doc_in_3500k": largest,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def cmd_counterfactual(args: argparse.Namespace) -> None:
    from make_counterfactual import (
        load_mapping,
        swap_sections,
        verify_mapped_against_corpus,
        verify_swapped,
    )

    mapping_path = Path(args.mapping)
    mapping = load_mapping(mapping_path)
    checked_against_corpus = False
    for name in TARGETS:
        base_path = PACKS / f"pack-{name}.jsonl"
        if not base_path.exists():
            raise SystemExit(f"missing {base_path}; run `pack` first")
        records = [
            json.loads(line)
            for line in base_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        original = [Section.from_record(record) for record in records]
        if not checked_against_corpus and name == "3500k":
            verify_mapped_against_corpus(mapping, original)
            checked_against_corpus = True
        swapped = swap_sections(original, mapping)
        verify_swapped(original, swapped, mapping)
        entries = [(section, count_tokens(section.render())) for section in swapped]
        base_tokens = sum(record.get("tokens", 0) for record in records)
        swapped_tokens = sum(tokens for _, tokens in entries)
        delta = abs(swapped_tokens - base_tokens) / max(1, base_tokens)
        if delta > 0.02:
            raise SystemExit(
                f"counterfactual {name} token delta {delta:.2%} exceeds 2%; "
                "choose replacements closer in length"
            )
        write_pack(
            name,
            entries,
            directory=PACKS / "counterfactual",
            manifest_dir=MANIFESTS / "counterfactual",
            extra={
                "counterfactual": True,
                "swap_map": str(mapping_path.relative_to(ROOT)),
                "swap_map_sha256": sha256_file(mapping_path),
                "token_delta_vs_base": round(delta, 4),
            },
        )


def cmd_verify(_: argparse.Namespace) -> None:
    loaded: dict[str, list[dict[str, Any]]] = {}
    for name in TARGETS:
        path = PACKS / f"pack-{name}.jsonl"
        if not path.exists():
            raise SystemExit(f"missing {path}; run `pack` first")
        loaded[name] = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        manifest = json.loads((MANIFESTS / f"pack-{name}.json").read_text())
        if manifest["sha256"] != sha256_file(path):
            raise SystemExit(f"{name}: manifest sha256 does not match {path}")
        if manifest["tokens_proxy"] > TARGETS[name]:
            raise SystemExit(f"{name}: {manifest['tokens_proxy']} exceeds target")
    ordered = sorted(TARGETS, key=lambda name: TARGETS[name])
    for small, large in zip(ordered, ordered[1:]):
        if loaded[small] != loaded[large][: len(loaded[small])]:
            raise SystemExit(f"{small} is not a prefix of {large}")
    log("verify: packs nested, manifests hashed, targets respected")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("fetch", help="clone public sources into data/raw")
    subparsers.add_parser("pack", help="build the nested 100k..3500k packs")
    counterfactual = subparsers.add_parser(
        "counterfactual", help="clone packs with entities renamed"
    )
    counterfactual.add_argument(
        "--mapping",
        default=str(ROOT / "data" / "counterfactual_entities.json"),
        help="JSON object mapping original entity -> replacement",
    )
    subparsers.add_parser("verify", help="check nesting, hashes, and targets")
    args = parser.parse_args(argv)
    {"fetch": cmd_fetch, "pack": cmd_pack, "counterfactual": cmd_counterfactual, "verify": cmd_verify}[
        args.command
    ](args)
    return 0


def log(message: str) -> None:
    print(f"[corpus] {message}", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
