#!/usr/bin/env python3
"""Day-1 smoke test for SubQ Savant 1.4 (chat) and Snap 1.3 (systemone).

Run from the repo root with SUBQ_API_KEY exported:

    python scripts/smoke_test.py

Checks, in order:
  1. the pinned model IDs are listed by GET /models (warns, does not fail);
  2. Savant answers through POST /chat/completions, returns non-null content,
     exposes reasoning, and reports cached_tokens > 0 on an identical repeat
     call (prefix caching);
  3. Snap answers POST /systemone with typed noul/score questions.

The systemone schema was pinned against the live API (input + state + a
questions object); the smoke test exercises one question of each type.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from subq_client import (
    SAVANT_MODEL,
    SNAP_MODEL,
    SubqClient,
    SubqError,
    build_messages,
    cached_tokens,
    message_text,
    reasoning_text,
)

# ~11K tokens of stable filler. Observed: a ~2.2K prefix never caches, while
# 11K and 33K prefixes do -- but only sometimes. Prefix caching is best-effort
# (likely load-balancer dependent), so the test measures it and warns.
ARCHIVE_FILLER = "Archive section 0000: the text is stable. " * 1000

SYSTEM_PROMPT = "Terse test harness. Reply with JSON only."


def check_models(client: SubqClient) -> None:
    try:
        data = client.list_models()
    except Exception as exc:  # noqa: BLE001 - introspection is best effort
        print(f"[models] skipped: {exc}")
        return
    ids = sorted(m.get("id", "") for m in data.get("data", []) if m.get("id"))
    preview = ", ".join(ids[:12]) + ("..." if len(ids) > 12 else "")
    print(f"[models] {len(ids)} available: {preview}")
    for pinned in (SAVANT_MODEL, SNAP_MODEL):
        if pinned not in ids:
            print(
                f"[models] WARNING: pinned id {pinned!r} not listed; "
                "verify the alias before batch runs"
            )


def check_savant(client: SubqClient) -> None:
    messages = build_messages(
        SYSTEM_PROMPT, ARCHIVE_FILLER, 'Return exactly {"ok": true}.'
    )
    hits: list[int] = []
    for attempt in range(1, 4):
        response = client.chat(messages, reasoning_effort="low", max_tokens=16_000)
        text = message_text(response)
        reasoning = reasoning_text(response)
        usage = response.get("usage") or {}
        cached = cached_tokens(response)
        hits.append(cached)
        print(
            f"[savant {attempt}] content={text!r} "
            f"reasoning_chars={len(reasoning)} "
            f"prompt_tokens={usage.get('prompt_tokens')} "
            f"cached_tokens={cached}"
        )
        if not text:
            raise AssertionError(
                "content is null: reasoning exhausted max_tokens "
                "(keep max_tokens >= 16000)"
            )
    if not any(hits):
        print(
            "[savant] WARNING: no prefix-cache hit across identical calls. "
            "Caching is best-effort; keep the prefix byte-identical and "
            "measure cached_tokens per run."
        )


def check_snap(client: SubqClient) -> None:
    response = client.systemone(
        state={
            "claim": "The eclipse in SAA 4 12 was observed in 763 BCE.",
            "citation": (
                "[SAA-04-012:r.5] In the month Simanu, the moon was eclipsed."
            ),
        },
        questions={
            "supported": {
                "type": "noul",
                "instructions": (
                    "Does the cited passage support the claim? "
                    "Return a probability that it does not."
                ),
            },
            "confidence": {
                "type": "score",
                "instructions": "How well does the cited passage support the claim?",
                "criteria": ["unsupported", "partially supported", "supported"],
            },
        },
    )
    print(f"[snap] {json.dumps(response)[:800]}")
    answers = response.get("answers") or {}
    if "noul" not in (answers.get("supported") or {}):
        raise AssertionError("systemone did not return a noul answer")
    if "score" not in (answers.get("confidence") or {}):
        raise AssertionError("systemone did not return a score answer")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=None, help="override SUBQ_BASE_URL")
    parser.add_argument("--skip-models", action="store_true")
    parser.add_argument("--skip-snap", action="store_true")
    args = parser.parse_args(argv)

    if not os.environ.get("SUBQ_API_KEY"):
        print(
            "SUBQ_API_KEY is not set.\n"
            "Put it in .env at the repo root:\n"
            "  cp .env.example .env\n"
            "  # then edit .env: SUBQ_API_KEY=sk-...\n"
            "Re-run: python scripts/smoke_test.py",
            file=sys.stderr,
        )
        return 2

    try:
        client = SubqClient(**({"base_url": args.base_url} if args.base_url else {}))
    except SubqError as exc:
        print(exc, file=sys.stderr)
        return 2

    try:
        if not args.skip_models:
            check_models(client)
        check_savant(client)
        if not args.skip_snap:
            check_snap(client)
    except (SubqError, AssertionError) as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1

    print("OK: both models reachable")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
