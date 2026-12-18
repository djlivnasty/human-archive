#!/usr/bin/env python3
"""Verify the recorded case before it is demoed.

Checks every citation the player can open:

* the passage id resolves in the stored 3.5M pack;
* the case data carries the exact stored text (no paraphrase);
* every model-returned quote is a verbatim substring of that passage;
* no "after the erasure" evidence comes from a work attributed to Plato;
* the case is labelled as a recorded run, and no credential string appears.

    python research/plato/city/verify_case.py
"""

from __future__ import annotations

import json
import os
import sys

from pipeline import (
    PACK,
    ROOT,
    is_plato,
    load_records,
    norm_ws,
    passages_of,
    partition,
)

CASE = ROOT / "web" / "data" / "city" / "case.json"
FAILURES: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        FAILURES.append(message)


def verify_evidence(label: str, evidence: list[dict], stored: dict[str, str], case: dict, surviving_only: bool) -> None:
    for item in evidence:
        pid = item.get("passage_id")
        check(pid in stored, f"{label}: passage {pid} not in the pack")
        if pid not in stored:
            continue
        shown = (case.get("passages") or {}).get(pid)
        check(shown is not None, f"{label}: passage {pid} missing from case data")
        if shown:
            check(shown["text"] == stored[pid], f"{label}: text drift for {pid}")
        check(
            norm_ws(item.get("quote", "")).casefold() in norm_ws(stored[pid]).casefold(),
            f"{label}: quote for {pid} is not verbatim",
        )
        if surviving_only:
            check(not is_plato({"doc_id": pid.split(":")[0]}), f"{label}: after-run cites removed Plato work {pid}")


def main() -> int:
    records = load_records()
    stored = passages_of(records)
    _, surviving = partition(records)
    surviving_ids = set(passages_of(surviving))

    case = json.loads(CASE.read_text(encoding="utf-8"))
    check(bool(case.get("meta", {}).get("recorded")), "case is not labelled as a recorded run")

    for run_name in ("before", "after"):
        run = case.get(run_name) or {}
        finding_ids = {f["slot"] for f in run.get("findings") or []}
        check(bool(finding_ids), f"{run_name}: no findings")
        for finding in run.get("findings") or []:
            verify_evidence(
                f"{run_name}/{finding['slot']}",
                finding.get("evidence") or [],
                stored,
                case,
                surviving_only=(run_name == "after"),
            )

    for change in case.get("changes") or []:
        for phase in ("before", "after"):
            finding = change.get(phase)
            if not finding:
                continue
            verify_evidence(
                f"change/{change['slot']}/{phase}",
                finding.get("evidence") or [],
                stored,
                case,
                surviving_only=(phase == "after"),
            )

    for review in (case.get("review") or {}).get("reviews") or []:
        verify_evidence("review", review.get("evidence") or [], stored, case, surviving_only=True)

    lead = case.get("lead") or {}
    for pid in (lead.get("citation"), lead.get("context_citation")):
        check(pid in stored, f"lead: passage {pid} not in the pack")
        check(pid in (case.get("passages") or {}), f"lead: passage {pid} not in case data")

    # No credentials in anything the browser receives.
    secrets = [os.environ.get("SUBQ_API_KEY", "")]
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.startswith("SUBQ_API_KEY="):
                secrets.append(line.partition("=")[2].strip())
    serialized = json.dumps(case)
    for secret in secrets:
        if secret and len(secret) > 8:
            check(secret not in serialized, "a SubQ API key appears in the case data")
    check("SUBQ_API_KEY" not in serialized, "SUBQ_API_KEY appears in the case data")

    if FAILURES:
        print(f"FAILED: {len(FAILURES)} problem(s)")
        for failure in FAILURES:
            print(" -", failure)
        return 1
    print(
        f"OK: {len(case.get('passages') or {})} passages, "
        f"{len(case.get('changes') or [])} changes, "
        f"{sum(len(f.get('evidence') or []) for f in case['before']['findings'])} before citations, "
        f"{sum(len(f.get('evidence') or []) for f in case['after']['findings'])} after citations - "
        "all resolve with verbatim quotes, no credentials."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
