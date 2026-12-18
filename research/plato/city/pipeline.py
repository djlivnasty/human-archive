#!/usr/bin/env python3
"""Shared plumbing for THE CITY THAT FORGOT PLATO.

The case is built on the real r4 archive (data/packs/pack-3500k.jsonl):

* every source keeps its stable ``[DOC_ID:SECTION]`` id;
* works attributed to Plato are excluded from the simulated surviving
  collection by the documented rule below;
* Savant returns structured findings, and every passage id and every quote
  is validated against the stored source before it can reach the screen.

No module here ever trusts a model-returned citation.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))

from subq_client import (  # noqa: E402
    SAVANT_MODEL,
    SubqClient,
    SubqError,
    build_messages,
    cached_tokens,
    message_text,
    reasoning_text,
)

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
PACK = ROOT / "data" / "packs" / "pack-3500k.jsonl"
CATALOG = ROOT / "data" / "manifests" / "catalog.json"
CHRONOLOGY = ROOT / "data" / "manifests" / "chronology.json"

#: TLG canon number for the Platonic corpus in this archive's doc ids.
PLATO_TLG = "TLG0059"

#: The exclusion rule used for the "after the erasure" corpus.
EXCLUSION_RULE = (
    "Exclude every section whose doc_id contains TLG0059 (the TLG canon "
    "number for Plato), including works whose authenticity is disputed "
    "(Cleitophon, Epinomis). Nothing else is removed."
)

SLOTS = [
    "will",
    "academy",
    "disciples",
    "birth",
    "soul",
    "goal",
    "unwritten",
    "one_dyad",
    "other",
]

STATUSES = [
    "direct_text",
    "later_testimony",
    "inference",
    "disputed",
    "unresolved",
    "unsupported",
]

SYSTEM = """You are the city archivist of an imagined Athens. The <archive> is real: a corpus of Mediterranean and Near Eastern antiquity in English translation, every section tagged [DOC_ID:SECTION]. The city must decide what it can honestly carve about Plato.

Rules:
- Read the whole archive before answering. Reconstruct only what the texts support; never invent a passage, a citation, a quotation or a person.
- Every finding cites passage IDs that appear in the archive, with a short exact quote copied from each cited passage.
- For each cited passage, name the person the passage actually discusses. Never assume a passage is about Plato because the claim is about Plato: Diogenes Laertius, book 8 is the life of Pythagoras, not the life of Plato.
- Use statuses: direct_text (the passage states it), later_testimony (a later author attributes or summarizes it), inference (your own reasoning from the passages), disputed (the sources conflict), unresolved (the archive cannot decide), unsupported (nothing in the archive supports it).
- Record conflicting testimony when sources disagree, and what remains unresolved.
- If the archive lacks the evidence, say so. Phrase gaps as "not in this archive".
"""

QUERY = """Fill the plaque for this question: "What did Plato teach that he never wrote down?"

Return JSON only, no prose and no code fences, in exactly this shape:
{
  "findings": [
    {
      "slot": "will|academy|disciples|birth|soul|goal|unwritten|one_dyad|other",
      "claim": "one sentence the city could carve",
      "status": "direct_text|later_testimony|inference|disputed|unresolved|unsupported",
      "evidence": [
        {"passage_id": "DOC_ID:SECTION", "person_discussed": "who the passage is actually about", "quote": "exact short substring of that passage"}
      ],
      "conflicting_testimony": "one sentence or null",
      "what_remains_unresolved": "one sentence or null",
      "explanation": "what the evidence supports, one or two sentences"
    }
  ],
  "central_question": {
    "status": "direct_text|later_testimony|inference|disputed|unresolved|unsupported",
    "answer": "what can honestly go on the plaque",
    "why": "why the archive can or cannot settle it"
  }
}

Give one finding for each of these slots when the archive has anything to say about it: will, academy, disciples, birth, soul, goal, unwritten, one_dyad. Add an "other" finding only if something important fits nowhere. Do not skip a slot just because the evidence is late or indirect: return it with status later_testimony and say what remains unresolved. If a work attributed to Plato is present in the archive, include at least one claim that rests on his own text, cited to it. Never pad a slot with no evidence. Keep every quote short. Do not cite a passage you have not read in the archive."""

REVIEW_QUERY = """You are auditing a set of plaque findings against the <archive>. Look specifically for:
1. mistaken identities - a passage about another person used as evidence about Plato;
2. multiple writers repeating the same underlying account (count it once);
3. overlooked counterevidence in the archive;
4. conclusions that go further than their citations.

Here are the findings to audit:
{findings}

Return JSON only:
{{
  "reviews": [
    {{
      "slot": "the audited slot",
      "verdict": "sound|overreached|misattributed|duplicated|contradicted|unresolved",
      "problem": "one sentence, or null if sound",
      "evidence": [{{"passage_id": "DOC_ID:SECTION", "person_discussed": "...", "quote": "exact short substring"}}],
      "correction": "one sentence the plaque should say instead, or null"
    }}
  ],
  "overall": "two sentences on how far the plaque can be trusted"
}}
Every passage id and quote is checked against the archive; invalid ones are dropped."""


# -- corpus -----------------------------------------------------------------


def load_records() -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in PACK.open(encoding="utf-8")
        if line.strip()
    ]


def is_plato(record: dict[str, Any]) -> bool:
    return PLATO_TLG in record["doc_id"]


def partition(records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Return (all records, surviving records after the documented exclusion)."""
    surviving = [record for record in records if not is_plato(record)]
    return records, surviving


def citation(record: dict[str, Any]) -> str:
    return f"{record['doc_id']}:{record['section']}"


def render(records: list[dict[str, Any]]) -> str:
    return "\n".join(f"[{citation(r)}] {r['text']}" for r in records)


def passages_of(records: list[dict[str, Any]]) -> dict[str, str]:
    return {citation(r): r["text"] for r in records}


def corpus_meta(records: list[dict[str, Any]], excluded: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    meta: dict[str, Any] = {
        "pack": "3500k",
        "sections": len(records),
        "tokens_proxy_estimate": sum(int(r.get("tokens", 0)) for r in records),
        "counts_note": (
            "tokens_proxy_estimate is the repository's section-level estimate "
            "(sum of the pack's token field), not a tokenizer count. The actual "
            "prompt_tokens reported by the API are recorded under usage."
        ),
    }
    if excluded is not None:
        works: dict[str, dict[str, Any]] = {}
        for record in excluded:
            entry = works.setdefault(
                record["doc_id"], {"sections": 0, "tokens": 0, "title": record.get("title", "")}
            )
            entry["sections"] += 1
            entry["tokens"] += int(record.get("tokens", 0))
        meta["exclusion_rule"] = EXCLUSION_RULE
        meta["excluded"] = {
            "sections": len(excluded),
            "tokens_proxy_estimate": sum(int(r.get("tokens", 0)) for r in excluded),
            "works": works,
        }
    return meta


# -- Savant -----------------------------------------------------------------


def ask_savant(
    client: SubqClient,
    archive: str,
    query: str,
    *,
    input_tokens: int,
    effort: str,
    max_tokens: int,
    cache_key: str,
    metadata: dict[str, str],
) -> dict[str, Any]:
    """One Savant request. Returns the raw response plus timing.

    A 3.5M-token request is itself most of a 5.5M tokens-per-minute budget, so a
    429 is retried only after the rolling minute has cleared - never with the
    short jittered backoff used for small requests.
    """
    messages = build_messages(SYSTEM, archive, query)
    started = time.time()
    response: dict[str, Any] | None = None
    for attempt in range(4):
        try:
            response = client.chat(
                messages,
                reasoning_effort=effort,
                max_tokens=max_tokens,
                input_tokens=input_tokens,
                prompt_cache_key=cache_key,
                metadata=metadata,
            )
            break
        except SubqError as exc:
            if attempt < 3 and exc.status == 429:
                print(
                    f"[429] waiting 90s for the tokens-per-minute window (attempt {attempt + 1}/4)",
                    file=sys.stderr,
                )
                time.sleep(90)
                continue
            if attempt < 3 and exc.status == 0:
                # Dropped connection or reset during a long upload.
                print(
                    f"[connection] retrying in 15s ({exc.body}) (attempt {attempt + 1}/4)",
                    file=sys.stderr,
                )
                time.sleep(15)
                continue
            raise
    if response is None:
        raise SubqError(429, "tokens-per-minute limit did not clear", "/chat/completions")
    elapsed = round(time.time() - started, 1)
    return {
        "response": response,
        "content": message_text(response) or "",
        "reasoning_chars": len(reasoning_text(response)),
        "usage": response.get("usage"),
        "cached_tokens": cached_tokens(response),
        "elapsed_seconds": elapsed,
        "model": SAVANT_MODEL,
        "reasoning_effort": effort,
        "max_tokens": max_tokens,
    }


# -- validation -------------------------------------------------------------


def norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse the first JSON object in a model answer (tolerates fences)."""
    cleaned = text.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass
    start = cleaned.find("{")
    if start < 0:
        raise ValueError("no JSON object in answer")
    depth = 0
    in_string = False
    escape = False
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return json.loads(cleaned[start : index + 1])
    raise ValueError("unbalanced JSON object in answer")


def validate_evidence(
    evidence: Any, passages: dict[str, str]
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    """Keep only evidence whose passage exists and whose quote is verbatim."""
    kept: list[dict[str, str]] = []
    rejected: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    if not isinstance(evidence, list):
        return kept, rejected
    for item in evidence:
        if not isinstance(item, dict):
            continue
        passage_id = str(item.get("passage_id") or "").strip()
        quote = norm_ws(str(item.get("quote") or ""))
        person = norm_ws(str(item.get("person_discussed") or ""))
        text = passages.get(passage_id)
        if text is None:
            rejected.append({"passage_id": passage_id, "quote": quote, "reason": "passage id not in eligible archive"})
            continue
        if not quote:
            rejected.append({"passage_id": passage_id, "quote": quote, "reason": "empty quote"})
            continue
        if quote.casefold() not in norm_ws(text).casefold():
            rejected.append({"passage_id": passage_id, "quote": quote, "reason": "quote not found verbatim"})
            continue
        key = (passage_id, quote.casefold())
        if key in seen:
            continue
        seen.add(key)
        kept.append({"passage_id": passage_id, "person_discussed": person, "quote": quote})
    return kept, rejected


def validate_findings(
    payload: dict[str, Any], passages: dict[str, str]
) -> tuple[list[dict[str, Any]], list[dict[str, str]], dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    rejected: list[dict[str, str]] = []
    for index, raw in enumerate(payload.get("findings") or []):
        if not isinstance(raw, dict):
            continue
        slot = str(raw.get("slot") or "other").strip()
        slot_valid = slot in SLOTS
        status = str(raw.get("status") or "unresolved").strip()
        status_valid = status in STATUSES
        kept, dropped = validate_evidence(raw.get("evidence"), passages)
        rejected.extend(dropped)
        findings.append(
            {
                "id": f"F{index + 1}",
                "slot": slot if slot_valid else "other",
                "slot_valid": slot_valid,
                "claim": norm_ws(str(raw.get("claim") or "")),
                "status": status if status_valid else "unresolved",
                "status_valid": status_valid,
                "evidence": kept,
                "conflicting_testimony": raw.get("conflicting_testimony"),
                "what_remains_unresolved": raw.get("what_remains_unresolved"),
                "explanation": norm_ws(str(raw.get("explanation") or "")),
            }
        )
    central_raw = payload.get("central_question") or {}
    central_status = str(central_raw.get("status") or "unresolved")
    central = {
        "status": central_status if central_status in STATUSES else "unresolved",
        "answer": norm_ws(str(central_raw.get("answer") or "")),
        "why": norm_ws(str(central_raw.get("why") or "")),
    }
    return findings, rejected, central


# -- metadata ---------------------------------------------------------------


def load_metadata() -> tuple[dict[str, Any], dict[str, Any]]:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    chronology = json.loads(CHRONOLOGY.read_text(encoding="utf-8"))
    return catalog, chronology


def passage_meta(doc_id: str, catalog: dict[str, Any], chronology: dict[str, Any]) -> dict[str, Any]:
    cat = catalog.get(doc_id) or {}
    chron = chronology.get(doc_id) or {}
    return {
        "author": chron.get("author") or cat.get("author") or "",
        "work": chron.get("work") or cat.get("title") or "",
        "date": chron.get("date") or "",
        "authenticity": chron.get("authenticity") or "",
        "language": cat.get("language") or "",
    }


def write_json(path: Path, value: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    try:
        shown = path.resolve().relative_to(ROOT)
    except ValueError:
        shown = path
    print(f"wrote {shown}")
