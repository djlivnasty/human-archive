#!/usr/bin/env python3
"""Extract the PHerc. 1667 transcription/translation from arXiv 2606.29085.

v2 (Nov 2026) is the papyrologically revised text and is what we use; v1 was
the initial June 2026 release.

Usage:
    python scripts/extract_vesuvius.py
"""

from __future__ import annotations

import argparse
import re
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "vesuvius"
ARXIV_URL = "https://arxiv.org/src/2606.29085v2"
TARBALL = RAW / "arxiv-2606.29085v2.tar.gz"
MEMBER = "sections/06-transcription.tex"
OUTPUT = RAW / "PHerc1667.txt"


def ensure_source(path: Path) -> Path:
    if path.exists() and path.stat().st_size:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    request = urllib.request.Request(
        ARXIV_URL, headers={"User-Agent": "TheHumanArchive/0.1 (research corpus)"}
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        path.write_bytes(response.read())
    return path


def read_member(tarball: Path, member: str = MEMBER) -> str:
    with tarfile.open(tarball, "r:gz") as tar:
        handle = tar.extractfile(member)
        if handle is None:
            raise SystemExit(f"{member} not found in {tarball}")
        return handle.read().decode("utf-8", errors="replace")


def clean_tex(text: str) -> str:
    text = re.sub(r"\\textgreek\{([^{}]*)\}", r"\1", text)
    for command in ("textbf", "emph", "textit", "textrm", "textsuperscript"):
        text = re.sub(rf"\\{command}\{{([^{{}}]*)\}}", r"\1", text)
    text = text.replace("\\noindent", " ").replace("\\par", " ")
    text = re.sub(r"\\[a-zA-Z]+\*?(?:\[[^\]]*\])?", " ", text)
    text = text.replace("{", "").replace("}", "")
    return " ".join(text.split())


def extract(tex: str) -> str:
    blocks: list[tuple[str, str, str]] = []
    column = "1-4"
    mode: str | None = None
    buffer: list[str] = []

    def flush() -> None:
        nonlocal buffer
        text = clean_tex("\n".join(buffer))
        if text:
            blocks.append((column, mode or "text", text))
        buffer = []

    for line in tex.splitlines():
        stripped = line.strip()
        heading = re.match(r"\\noindent\\textbf\{Coll?\.\s*~?\s*([0-9\-]+)\}", stripped)
        if heading:
            flush()
            column = heading.group(1)
            continue
        if "\\begin{transcription}" in stripped:
            flush()
            mode = "transcription"
            continue
        if "\\end{transcription}" in stripped:
            flush()
            mode = None
            continue
        if stripped == "\\transversion":
            flush()
            mode = "translation"
            continue
        if "\\end{transpair}" in stripped:
            flush()
            mode = None
            continue
        if mode is None and stripped.startswith("{\\footnotesize"):
            note = re.sub(r"^\{\\footnotesize\s*", "", stripped)
            note = re.sub(r"\}$", "", note)
            blocks.append((column, "note", clean_tex(note)))
            continue
        if mode is None and "lost margin" in stripped:
            blocks.append((column, "margin", "lost margin"))
            continue
        if mode is None and "- - - - -" in stripped:
            blocks.append((column, "margin", "column break"))
            continue
        if mode:
            buffer.append(line)
    flush()

    lines = [
        "# PHerc. 1667 -- Stoic ethics treatise",
        "# Source: arXiv 2606.29085v2, sections/06-transcription.tex",
        "# Sections are marked col. N; lacunae are [...].",
        "",
    ]
    current = None
    for col, kind, text in blocks:
        if col != current:
            lines.append(f"col. {col}")
            current = col
        lines.append(f"{kind}: {text}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=TARBALL)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)

    tarball = ensure_source(args.source)
    output = extract(read_member(tarball))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    print(f"wrote {len(output):,} chars -> {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
